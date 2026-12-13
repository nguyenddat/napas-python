import base64
import json
import ssl
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx

from core.settings import Settings
from modules.membership.services import transit
from modules.membership.services.member_security import decrypt_key, encrypt_key


class TransitTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        self.token = self.path / "token"
        self.token.write_text("test-token-one", encoding="ascii")
        self.settings = Settings(_env_file=None, openbao_url="https://bao.test:8200", openbao_token_file=self.token, openbao_ca_file=self.path / "ca")
        self.member = str(uuid4())
        self.calls = []
        self.options = []
        self.ciphertext = "vault:v1:" + base64.b64encode(bytes(31)).decode()
        self.response = httpx.Response(200, json={"data": {"ciphertext": self.ciphertext}})
        real_client = httpx.Client
        context = ssl.create_default_context()

        def handle(request):
            self.calls.append(request)
            if isinstance(self.response, Exception):
                raise self.response
            return self.response

        def client(**options):
            self.options.append(options)
            return real_client(transport=httpx.MockTransport(handle), **options)

        for target, effect in [("ssl.create_default_context", None), ("httpx.Client", client)]:
            mock = patch(target, side_effect=effect, return_value=context) if effect is None else patch(target, side_effect=effect)
            mock.start()
            self.addCleanup(mock.stop)

    def test_payload_transport_and_atomic_token_replacement(self):
        self.assertEqual(transit.request(self.settings, "encrypt", "UEVN", self.member), self.ciphertext)
        payload = json.loads(self.calls[-1].content)
        self.assertEqual(payload, {"plaintext": "UEVN", "associated_data": base64.b64encode(self.member.encode()).decode()})
        self.assertEqual(self.calls[-1].url.path, "/v1/transit/encrypt/napas-member-escrow")
        self.assertFalse(self.options[-1]["trust_env"])
        self.assertFalse(self.options[-1]["follow_redirects"])
        self.assertTrue(self.options[-1]["verify"].check_hostname)
        replacement = self.path / "next"
        replacement.write_text("test-token-two", encoding="ascii")
        replacement.replace(self.token)
        transit.request(self.settings, "encrypt", "UEVN", self.member)
        self.assertEqual(self.calls[-1].headers["X-Vault-Token"], "test-token-two")
        self.token.unlink()
        with self.assertRaises(OSError):
            transit.request(self.settings, "encrypt", "UEVN", self.member)
        self.assertEqual(len(self.calls), 2)

    def test_errors_bounds_and_no_retry(self):
        for response in [
            httpx.Response(403),
            httpx.Response(503),
            httpx.Response(302, headers={"Location": "https://evil.test"}),
            httpx.Response(200, content=b"bad-json"),
            httpx.Response(200, json={"data": {}}),
            httpx.Response(200, json={"data": {"ciphertext": 1}}),
            httpx.Response(200, content=b"x" * 16385),
            httpx.ReadTimeout("test timeout"),
            httpx.ConnectError("test TLS failure"),
        ]:
            with self.subTest(response=type(response).__name__):
                self.response = response
                before = len(self.calls)
                with self.assertRaises((httpx.HTTPError, ValueError, KeyError, TypeError)):
                    transit.request(self.settings, "encrypt", "UEVN", self.member)
                self.assertEqual(len(self.calls), before + 1)

    def test_encrypt_rejects_malformed_version_base64_and_aead_structure(self):
        encoded = self.ciphertext.split(":")[2]
        for ciphertext in [
            "vault:v1:!!!",
            "vault:v0:" + encoded,
            "vault:v01:" + encoded,
            "vault:v-1:" + encoded,
            "vault:v1:",
            "vault:v1:" + encoded + ":extra",
            self.ciphertext + "\n",
            "vault:v1:" + base64.b64encode(bytes(27)).decode(),
            "vault:v1:" + base64.b64encode(bytes(30)).decode(),
            "vault:v1:" + base64.b64encode(bytes(32)).decode(),
        ]:
            with self.subTest(ciphertext=ciphertext):
                self.response = httpx.Response(200, json={"data": {"ciphertext": ciphertext}})
                with patch("modules.membership.services.member_security.get_settings", return_value=self.settings), self.assertRaises(ValueError):
                    encrypt_key("PEM", self.member)
        self.response = httpx.Response(200, json={"data": {"ciphertext": "vault:v42:" + encoded}})
        self.assertEqual(transit.request(self.settings, "encrypt", "UEVN", self.member), "vault:v42:" + encoded)

    def test_partial_config_invalid_ca_token_and_member(self):
        for changes in [
            {"openbao_url": None},
            {"openbao_url": "http://bao.test"},
            {"openbao_url": "https://user:pass@bao.test"},
            {"openbao_url": "https://bao.test/other"},
            {"openbao_ca_file": None},
            {"openbao_token_file": self.path},
        ]:
            with self.subTest(fields=list(changes)), self.assertRaises((ValueError, OSError)):
                transit.request(self.settings.model_copy(update=changes), "encrypt", "UEVN", self.member)
        for value in ["", " ", "token with spaces", "x" * 4097]:
            self.token.write_text(value, encoding="ascii")
            with self.assertRaises(ValueError):
                transit.request(self.settings, "encrypt", "UEVN", self.member)
        self.token.write_text("test-token", encoding="ascii")
        with patch("ssl.create_default_context", side_effect=ssl.SSLError("invalid CA")), self.assertRaises(ssl.SSLError):
            transit.request(self.settings, "encrypt", "UEVN", self.member)
        with self.assertRaises(ValueError):
            transit.request(self.settings, "decrypt", "value", "not-a-uuid")
        self.assertEqual(self.calls, [])

    def test_formats_and_no_plaintext_or_aes_fallback(self):
        with patch("modules.membership.services.member_security.get_settings", return_value=Settings(_env_file=None)):
            with self.assertRaises(ValueError):
                encrypt_key("PEM", self.member)
        with patch("modules.membership.services.member_security.get_settings", return_value=Settings(_env_file=None, allow_admin_key_export=True)):
            self.assertIsNone(encrypt_key("PEM", self.member))
        settings = self.settings.model_copy(update={"allow_admin_key_export": True})
        self.response = httpx.Response(403)
        with patch("modules.membership.services.member_security.get_settings", return_value=settings):
            with self.assertRaises(httpx.HTTPError):
                encrypt_key("PEM", self.member)
            for envelope in ["other:v1:data", "openbao:v2:data", "aesgcm:v2:data"]:
                with self.assertRaises(ValueError):
                    decrypt_key(envelope, self.member)
            for plaintext in ["!!!", base64.b64encode(b"not PEM").decode()]:
                self.response = httpx.Response(200, json={"data": {"plaintext": plaintext}})
                with self.assertRaises(ValueError):
                    decrypt_key("openbao:v1:vault:v1:example", self.member)
