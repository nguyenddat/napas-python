import ssl
from functools import cache

import httpx


@cache
def tls_context() -> ssl.SSLContext:
    # Mỗi httpx.Client mặc định tạo SSLContext mới và nạp lại kho CA (~14 ms CPU/lần trong container).
    # Tạo một lần cho mỗi tiến trình rồi dùng chung; kết nối vẫn mở theo từng client nên cân bằng tải ClusterIP không đổi.
    return httpx.create_ssl_context(trust_env=False)
