import base64
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch
from uuid import UUID

import test_member_access
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from idempotency_support import fresh_context
from sqlalchemy import delete, event, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from common.type_formatters import utc_now
from modules.membership.repositories.member_access import MemberAccessRepository
from modules.membership.repositories.membership import ParticipantRepository
from modules.membership.schemas.member_access import KeyProof
from modules.membership.services import member_access
from services.participants.modules.membership.models.membership import MemberSession, Participant, ParticipantStatusEvent

REGISTRATION = "/v1/member/key-registration"


class KeyRegistrationTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = test_member_access.MemberAccessTests.asyncSetUp
    submit = test_member_access.MemberAccessTests.submit
    approve = test_member_access.MemberAccessTests.approve
    create_account = test_member_access.MemberAccessTests.create_account
    sign_in = test_member_access.MemberAccessTests.sign_in

    async def prepare_proof(self):
        await self.create_account()
        token = (await self.sign_in()).cookies["napas_member_session"]
        download = await self.member.post("/v1/member/private-key")
        self.assertEqual(download.status_code, 200)
        private = serialization.load_pem_private_key(download.content, password=None)
        challenge = await self.member.post(REGISTRATION + "/challenge")
        self.assertEqual(challenge.status_code, 200, challenge.text)
        text = challenge.json()["challenge"]
        proof = {"challenge": text, "signature": base64.b64encode(private.sign(text.encode("ascii"))).decode("ascii")}
        return token, private, proof

    async def activate(self):
        return await self.client.patch("/v1/participants/BANK-A/status", json={"status": "ACTIVE", "reason": "Đã xác minh khóa"})

    async def prepare_admin_export(self):
        settings = self.settings.model_copy(update={"key_delivery_secret": None, "allow_admin_key_export": True})
        with patch("modules.membership.services.member_security.get_settings", return_value=settings):
            approved = await self.approve(await self.submit())
        self.assertEqual(approved.status_code, 201, approved.text)
        private = serialization.load_pem_private_key(approved.json()["private_key"].encode("ascii"), password=None)
        self.assertEqual((await self.client.put("/v1/member/credentials/BANK-A", json={"password": self.password})).status_code, 200)
        token = (await self.sign_in()).cookies["napas_member_session"]
        return settings, private, token

    async def test_admin_export_requires_member_proof_before_activation(self):
        settings, private, _ = await self.prepare_admin_export()
        with Session(self.engine) as session:
            member = session.scalar(select(Participant))
            self.assertIsNone(member.key_envelope)
            self.assertIsNone(member.key_claimed_at)
            self.assertIsNone(member.key_registered_at)
            self.assertTrue(member.key_registration_required)
        self.assertEqual((await self.activate()).status_code, 409)
        with patch("modules.membership.services.member_access.get_settings", return_value=settings):
            # Admin key và PEM không thay thế phiên thành viên trong hai endpoint proof.
            self.assertEqual((await self.client.post(REGISTRATION + "/challenge", headers={"Origin": settings.member_origin})).status_code, 401)
            challenge = await self.member.post(REGISTRATION + "/challenge")
            self.assertEqual(challenge.status_code, 200, challenge.text)
            text = challenge.json()["challenge"]
            proof = {"challenge": text, "signature": base64.b64encode(private.sign(text.encode("ascii"))).decode("ascii")}
            self.assertEqual((await self.client.post(REGISTRATION, json=proof, headers={"Origin": settings.member_origin})).status_code, 401)
            self.assertEqual((await self.member.post("/v1/member/private-key")).status_code, 409)
            self.assertEqual((await self.member.post(REGISTRATION, json=proof)).status_code, 200)
            self.assertEqual((await self.member.post(REGISTRATION, json=proof)).status_code, 409)
            self.assertEqual((await self.member.post(REGISTRATION + "/challenge")).status_code, 409)
        self.assertEqual((await self.activate()).status_code, 200)
        with Session(self.engine) as session:
            member = session.scalar(select(Participant))
            self.assertIsNone(member.key_claimed_at)
            self.assertIsNotNone(member.key_registered_at)
            self.assertEqual(member.key_registration_public_key, member.public_key)
            self.assertEqual(member.updated_by, "participants.admin")

    async def test_admin_export_proof_rejects_wrong_key_session_expiry_and_disabled_opt_in(self):
        settings, private, _ = await self.prepare_admin_export()
        self.assertEqual((await self.member.post(REGISTRATION + "/challenge")).status_code, 409)
        with patch("modules.membership.services.member_access.get_settings", return_value=settings):
            text = (await self.member.post(REGISTRATION + "/challenge")).json()["challenge"]
            proof = {"challenge": text, "signature": base64.b64encode(private.sign(text.encode("ascii"))).decode("ascii")}
            wrong = {**proof, "signature": base64.b64encode(Ed25519PrivateKey.generate().sign(text.encode("ascii"))).decode("ascii")}
            self.assertEqual((await self.member.post(REGISTRATION, json=wrong)).status_code, 409)
            self.assertEqual((await self.member.post(REGISTRATION, json={**proof, "signature": "!" * 88})).status_code, 409)
            with patch("modules.membership.services.member_access.get_settings", return_value=self.settings):
                self.assertEqual((await self.member.post(REGISTRATION, json=proof)).status_code, 409)
            with Session(self.engine) as session, session.begin():
                session.scalar(select(MemberSession)).key_challenge_expires_at = utc_now() - timedelta(seconds=1)
            self.assertEqual((await self.member.post(REGISTRATION, json=proof)).status_code, 409)
            fresh = (await self.member.post(REGISTRATION + "/challenge")).json()["challenge"]
            proof = {"challenge": fresh, "signature": base64.b64encode(private.sign(fresh.encode("ascii"))).decode("ascii")}
            await self.create_account("BANK-B", "REG-B")
            await self.sign_in("BANK-B")
            self.assertEqual((await self.member.post(REGISTRATION, json=proof)).status_code, 409)
            await self.sign_in()
            self.assertEqual((await self.member.post(REGISTRATION, json=proof)).status_code, 409)
        self.assertEqual((await self.activate()).status_code, 409)
        with Session(self.engine) as session:
            self.assertTrue(all(row.key_registered_at is None for row in session.scalars(select(Participant))))

    async def test_admin_export_opt_in_does_not_bypass_pending_escrow(self):
        await self.create_account()
        await self.sign_in()
        settings = self.settings.model_copy(update={"allow_admin_key_export": True})
        with patch("modules.membership.services.member_access.get_settings", return_value=settings):
            self.assertEqual((await self.member.post(REGISTRATION + "/challenge")).status_code, 409)
            download = await self.member.post("/v1/member/private-key")
            self.assertEqual(download.status_code, 200)
            self.assertEqual((await self.member.post(REGISTRATION + "/challenge")).status_code, 200)

    async def test_admin_export_registration_rechecks_absence_of_pending_escrow(self):
        settings, private, _ = await self.prepare_admin_export()
        original = MemberAccessRepository.register_key
        with patch("modules.membership.services.member_access.get_settings", return_value=settings):
            text = (await self.member.post(REGISTRATION + "/challenge")).json()["challenge"]
            proof = {"challenge": text, "signature": base64.b64encode(private.sign(text.encode("ascii"))).decode("ascii")}

            def changed(repository, participant, digest, challenge, now, allow_admin_export=False):
                with Session(self.engine) as session, session.begin():
                    session.get(Participant, participant.id).key_envelope = "pending-escrow"
                return original(repository, participant, digest, challenge, now, allow_admin_export=allow_admin_export)

            with patch.object(MemberAccessRepository, "register_key", changed):
                self.assertEqual((await self.member.post(REGISTRATION, json=proof)).status_code, 409)
        with Session(self.engine) as session:
            member = session.scalar(select(Participant))
            self.assertIsNone(member.key_registered_at)
            self.assertIsNone(member.key_claimed_at)
            self.assertEqual(session.scalar(select(MemberSession)).key_challenge, text)

    async def test_proof_gates_activation_and_is_one_time(self):
        _, _, proof = await self.prepare_proof()
        self.assertEqual((await self.activate()).status_code, 409)
        with Session(self.engine) as session:
            self.assertEqual(len(session.scalars(select(ParticipantStatusEvent)).all()), 1)
        result = await self.member.post(REGISTRATION, json=proof)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json(), {"registered": True})
        self.assertEqual(result.headers["cache-control"], "no-store")
        self.assertNotIn("PRIVATE KEY", result.text)
        self.assertEqual((await self.member.post(REGISTRATION, json=proof)).status_code, 409)
        self.assertEqual((await self.member.post(REGISTRATION + "/challenge")).status_code, 409)
        self.assertEqual((await self.activate()).status_code, 200)
        self.assertEqual((await self.member.get("/v1/member/me")).json()["key_status"], "CLAIMED")
        with Session(self.engine) as session:
            participant = session.scalar(select(Participant))
            self.assertIsNotNone(participant.key_registered_at)
            self.assertEqual(participant.key_registration_public_key, participant.public_key)
            self.assertTrue(participant.key_registration_required)
            self.assertIsNone(participant.key_envelope)
            self.assertIsNone(session.scalar(select(MemberSession)).key_challenge)
        self.assertEqual((await self.member.patch("/v1/participants/BANK-A/status", json={"status": "SUSPENDED", "reason": "x"})).status_code, 401)
        await self.client.patch("/v1/participants/BANK-A/status", json={"status": "SUSPENDED", "reason": "Tạm dừng"})
        self.assertEqual((await self.activate()).status_code, 200)

    async def test_challenge_requires_claim_and_member_authentication(self):
        await self.create_account()
        self.assertEqual((await self.member.post(REGISTRATION + "/challenge")).status_code, 401)
        self.assertEqual((await self.member.post(REGISTRATION, json={"challenge": "x", "signature": "a" * 88})).status_code, 401)
        await self.sign_in()
        self.assertEqual((await self.member.post(REGISTRATION + "/challenge")).status_code, 409)
        self.assertEqual((await self.activate()).status_code, 409)
        for kwargs in [{"json": {"code": "BANK-B"}}, {"params": {"code": "BANK-B"}}]:
            self.assertEqual((await self.member.post(REGISTRATION + "/challenge", **kwargs)).status_code, 422)

    async def test_wrong_member_key_malformed_signature_and_expiry(self):
        _, _, proof = await self.prepare_proof()
        wrong_key = Ed25519PrivateKey.generate()
        wrong = {**proof, "signature": base64.b64encode(wrong_key.sign(proof["challenge"].encode())).decode()}
        for body, expected in [
            (wrong, 409),
            ({**proof, "signature": "!" * 88}, 409),
            ({**proof, "signature": base64.b64encode(b"x" * 66).decode()}, 409),
            ({**proof, "signature": "short"}, 422),
            ({**proof, "code": "BANK-B"}, 422),
            ({**proof, "challenge": "é"}, 409),
        ]:
            self.assertEqual((await self.member.post(REGISTRATION, json=body)).status_code, expected)
        await self.create_account("BANK-B", "REG-B")
        await self.sign_in("BANK-B")
        self.assertEqual((await self.member.post(REGISTRATION, json=proof)).status_code, 409)
        await self.sign_in()
        self.assertEqual((await self.member.post(REGISTRATION, json=proof)).status_code, 409)
        with Session(self.engine) as session:
            self.assertTrue(all(row.key_registered_at is None for row in session.scalars(select(Participant))))

    async def test_replacement_and_expiry_invalidate_old_challenge(self):
        _, private, proof = await self.prepare_proof()
        second = (await self.member.post(REGISTRATION + "/challenge")).json()
        self.assertNotEqual(second["challenge"], proof["challenge"])
        self.assertEqual((await self.member.post(REGISTRATION, json=proof)).status_code, 409)
        proof = {"challenge": second["challenge"], "signature": base64.b64encode(private.sign(second["challenge"].encode())).decode()}
        with Session(self.engine) as session, session.begin():
            session.scalar(select(MemberSession)).key_challenge_expires_at = utc_now() - timedelta(seconds=1)
        self.assertEqual((await self.member.post(REGISTRATION, json=proof)).status_code, 409)
        self.assertEqual((await self.activate()).status_code, 409)

    async def test_changed_public_key_invalidates_challenge_and_registration(self):
        _, _, proof = await self.prepare_proof()
        with Session(self.engine) as session, session.begin():
            participant = session.scalar(select(Participant))
            original = participant.public_key
            participant.public_key = (
                Ed25519PrivateKey.generate()
                .public_key()
                .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
                .decode()
            )
        self.assertEqual((await self.member.post(REGISTRATION, json=proof)).status_code, 409)
        with Session(self.engine) as session, session.begin():
            session.scalar(select(Participant)).public_key = original
        self.assertEqual((await self.member.post(REGISTRATION, json=proof)).status_code, 200)
        with Session(self.engine) as session, session.begin():
            session.scalar(select(Participant)).public_key = "changed"
        self.assertEqual((await self.activate()).status_code, 409)

    async def test_parallel_proofs_have_one_winner(self):
        token, _, proof = await self.prepare_proof()

        def prove(_):
            try:
                member_access.prove_key(token, KeyProof(**proof), fresh_context())
                return 200
            except Exception as error:
                return error.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(prove, range(2))), [200, 409])

    async def test_activation_rechecks_proven_key_atomically(self):
        _, _, proof = await self.prepare_proof()
        self.assertEqual((await self.member.post(REGISTRATION, json=proof)).status_code, 200)
        original = ParticipantRepository.change_status

        def changed(repository, identifier, previous_status, status, actor):
            with Session(self.engine) as session, session.begin():
                session.get(Participant, identifier).public_key = "changed-after-service-check"
            return original(repository, identifier, previous_status, status, actor)

        with patch.object(ParticipantRepository, "change_status", changed):
            result = await self.activate()
        self.assertEqual(result.status_code, 409)
        with Session(self.engine) as session:
            self.assertEqual(session.scalar(select(Participant)).status, "INACTIVE")
            self.assertEqual(len(session.scalars(select(ParticipantStatusEvent)).all()), 1)

    async def test_commit_failure_rolls_back_registration_and_consumption(self):
        _, _, proof = await self.prepare_proof()

        def fail_commit(connection):
            raise SQLAlchemyError("test commit failure")

        event.listen(self.engine, "commit", fail_commit)
        try:
            result = await self.member.post(REGISTRATION, json=proof)
            self.assertEqual(result.status_code, 503)
            self.assertNotIn("PRIVATE KEY", result.text)
        finally:
            event.remove(self.engine, "commit", fail_commit)
        with Session(self.engine) as session:
            self.assertIsNone(session.scalar(select(Participant)).key_registered_at)
            self.assertEqual(session.scalar(select(MemberSession)).key_challenge, proof["challenge"])
        self.assertEqual((await self.member.post(REGISTRATION, json=proof)).status_code, 200)

    async def test_atomic_update_rechecks_authorization_key_and_time(self):
        token, _, proof = await self.prepare_proof()
        original = MemberAccessRepository.register_key
        with Session(self.engine) as session:
            saved_public = session.scalar(select(Participant)).public_key
        for change in ["revoked", "expired", "challenge_expired", "terminated", "key", "challenge"]:
            with self.subTest(change=change):
                # Khôi phục fixture sau mỗi trường hợp, chỉ dùng dữ liệu giả trong DB tạm.
                with Session(self.engine) as session, session.begin():
                    member = session.scalar(select(Participant))
                    member.status = "INACTIVE"
                    member.public_key = saved_public
                    session.execute(delete(MemberSession))
                    session.add(
                        MemberSession(
                            participant_id=member.id,
                            token_hash=member_access.token_digest(token),
                            expires_at=utc_now() + timedelta(hours=1),
                            key_challenge=proof["challenge"],
                            key_challenge_expires_at=utc_now() + timedelta(minutes=5),
                        )
                    )
                # Giữ UUID phiên trong challenge để kiểm tra ràng buộc của bước xác minh.
                with Session(self.engine) as session, session.begin():
                    session.scalar(select(MemberSession)).id = UUID(proof["challenge"].split(":")[4])

                def changed(repository, participant, digest, challenge, now, allow_admin_export=False):
                    with Session(self.engine) as session, session.begin():
                        member = session.scalar(select(Participant))
                        login = session.scalar(select(MemberSession))
                        if change == "revoked":
                            session.delete(login)
                        elif change == "expired":
                            login.expires_at = now - timedelta(seconds=1)
                        elif change == "challenge_expired":
                            login.key_challenge_expires_at = now - timedelta(seconds=1)
                        elif change == "terminated":
                            member.status = "TERMINATED"
                        elif change == "key":
                            member.public_key = "changed"
                        else:
                            login.key_challenge = "changed"
                    return original(repository, participant, digest, challenge, now, allow_admin_export=allow_admin_export)

                with patch.object(MemberAccessRepository, "register_key", changed):
                    result = await self.member.post(REGISTRATION, json=proof)
                self.assertEqual(result.status_code, 409, result.text)
                with Session(self.engine) as session:
                    self.assertIsNone(session.scalar(select(Participant)).key_registered_at)
