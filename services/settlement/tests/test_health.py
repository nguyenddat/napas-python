import asyncio
import threading
import unittest

import anyio.to_thread
import httpx

from main import app


class HealthUnderLoadTests(unittest.IsolatedAsyncioTestCase):
    async def test_health_answers_while_all_worker_threads_are_busy(self) -> None:
        # Mô phỏng tải: mọi luồng xử lý handler đồng bộ đang chờ DB/HTTP. Probe /health không được xếp hàng sau chúng,
        # nếu không kubelet coi pod hỏng và gỡ khỏi Service (readiness) hoặc khởi động lại (liveness) đúng lúc tải cao.
        limiter = anyio.to_thread.current_default_thread_limiter()
        limiter.total_tokens = 1
        release = threading.Event()
        busy = asyncio.create_task(anyio.to_thread.run_sync(release.wait))
        await asyncio.sleep(0.05)
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://health.test") as client:
                response = await asyncio.wait_for(client.get("/health"), timeout=2)
            self.assertEqual(response.status_code, 200)
        finally:
            release.set()
            await busy
