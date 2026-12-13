import base64
import hashlib
import secrets

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from core.settings import get_settings

from . import transit


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=32768, r=8, p=3, maxmem=64 * 1024 * 1024)
    return salt.hex() + ":" + digest.hex()


def verify_password(password: str, stored: str) -> bool:
    salt, _ = stored.split(":")
    return secrets.compare_digest(hash_password(password, bytes.fromhex(salt)), stored)


def delivery_cipher() -> AESGCM | None:
    secret = get_settings().key_delivery_secret
    if secret is None:
        return None
    key = base64.b64decode(secret.get_secret_value(), validate=True)
    if len(key) != 32:
        raise ValueError("Invalid delivery configuration")
    return AESGCM(key)


def encrypt_key(pem: str, member_id: str) -> str | None:
    settings = get_settings()
    if transit.configured(settings):
        ciphertext = transit.request(settings, "encrypt", base64.b64encode(pem.encode("ascii")).decode("ascii"), member_id)
        return "openbao:v1:" + ciphertext
    cipher = delivery_cipher()
    if cipher is None:
        if settings.allow_admin_key_export:
            return None
        raise ValueError("Key delivery is not configured")
    nonce = secrets.token_bytes(12)
    return "aesgcm:v1:" + base64.b64encode(nonce + cipher.encrypt(nonce, pem.encode("ascii"), member_id.encode("ascii"))).decode("ascii")


def decrypt_key(envelope: str, member_id: str) -> bytes:
    if len(envelope) > 8192:
        raise ValueError("Oversized key envelope")
    if envelope.startswith("openbao:v1:"):
        encoded = transit.request(get_settings(), "decrypt", envelope.removeprefix("openbao:v1:"), member_id)
        pem = base64.b64decode(encoded, validate=True)
    else:
        encoded = envelope.removeprefix("aesgcm:v1:")
        if ":" in encoded:
            raise ValueError("Unknown key envelope format")
        cipher = delivery_cipher()
        if cipher is None:
            raise ValueError("Missing delivery configuration")
        data = base64.b64decode(encoded, validate=True)
        pem = cipher.decrypt(data[:12], data[12:], member_id.encode("ascii"))
    if len(pem) > 4096 or not isinstance(serialization.load_pem_private_key(pem, password=None), Ed25519PrivateKey):
        raise ValueError("Invalid member private key")
    return pem


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
