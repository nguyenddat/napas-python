import base64
import json
import re
import ssl
from urllib.parse import urlsplit
from uuid import UUID

import httpx

from core.settings import Settings

KEY_NAME = "napas-member-escrow"
MAX_RESPONSE_BYTES = 16384


def configured(settings: Settings) -> bool:
    return any(value is not None for value in (settings.openbao_url, settings.openbao_token_file, settings.openbao_ca_file))


def request(settings: Settings, operation: str, value: str, member_id: str) -> str:
    # 1. Chỉ tin endpoint HTTPS và CA/token do người vận hành cấu hình ngoài source.
    if not settings.openbao_url or not settings.openbao_token_file or not settings.openbao_ca_file:
        raise ValueError("Incomplete OpenBao configuration")
    url = urlsplit(settings.openbao_url)
    if url.scheme != "https" or not url.hostname or url.username or url.password or url.path not in {"", "/"} or url.query or url.fragment:
        raise ValueError("Invalid OpenBao endpoint")
    if operation not in {"encrypt", "decrypt"} or str(UUID(member_id)) != member_id or len(value) > 8192:
        raise ValueError("Invalid Transit input")
    with settings.openbao_token_file.open("rb") as stream:
        token = stream.read(4097).decode("ascii").strip()
    if not token or len(token) > 4096 or any(character.isspace() for character in token):
        raise ValueError("Invalid OpenBao credential")
    context = ssl.create_default_context(cafile=str(settings.openbao_ca_file))
    payload = {"associated_data": base64.b64encode(member_id.encode("ascii")).decode("ascii")}
    payload["plaintext" if operation == "encrypt" else "ciphertext"] = value
    # 2. Đọc credential mỗi lần, giới hạn thời gian/body, không retry/redirect/proxy môi trường.
    with httpx.Client(verify=context, timeout=httpx.Timeout(4, connect=2), follow_redirects=False, trust_env=False) as client:
        with client.stream(
            "POST",
            settings.openbao_url.rstrip("/") + f"/v1/transit/{operation}/{KEY_NAME}",
            headers={"X-Vault-Token": token},
            json=payload,
        ) as response:
            response.raise_for_status()
            body = bytearray()
            for chunk in response.iter_bytes():
                body.extend(chunk)
                if len(body) > MAX_RESPONSE_BYTES:
                    raise ValueError("Oversized Transit response")
            data = json.loads(body)
    result = data["data"]["ciphertext" if operation == "encrypt" else "plaintext"]
    if not isinstance(result, str) or not result or len(result) > 8192:
        raise ValueError("Invalid Transit response")
    if operation == "encrypt":
        match = re.fullmatch(r"vault:v[1-9][0-9]*:([A-Za-z0-9+/]+={0,2})", result)
        if match is None:
            raise ValueError("Invalid Transit ciphertext")
        encrypted = base64.b64decode(match[1], validate=True)
        # AES-GCM96 cố định: nonce 12 byte, ciphertext dài bằng plaintext và tag 16 byte.
        if len(encrypted) != len(base64.b64decode(value, validate=True)) + 28 or base64.b64encode(encrypted).decode("ascii") != match[1]:
            raise ValueError("Invalid Transit ciphertext")
    return result
