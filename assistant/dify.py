import json

import httpx
from django.conf import settings


class DifyError(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


class DifyClient:
    def __init__(self):
        self.base = getattr(settings, "DIFY_API_BASE", "").rstrip("/")
        self.key = getattr(settings, "DIFY_API_KEY", "")
        if not self.base or not self.key:
            raise DifyError("not_configured", "DIFY_API_BASE / DIFY_API_KEY 未配置")
        self.timeout = httpx.Timeout(connect=10, read=120, write=30, pool=10)

    def stream(self, *, query, user, conversation_id="", inputs=None):
        body = {
            "inputs": inputs or {},
            "query": query,
            "response_mode": "streaming",
            "conversation_id": conversation_id,
            "user": user,
        }
        with httpx.Client(timeout=self.timeout) as client:
            with client.stream(
                "POST",
                f"{self.base}/chat-messages",
                headers={
                    "Authorization": f"Bearer {self.key}",
                    "Content-Type": "application/json",
                },
                json=body,
            ) as response:
                if response.status_code >= 400:
                    detail = response.read().decode("utf-8", "ignore")[:300]
                    raise DifyError(
                        "upstream_http", f"{response.status_code}: {detail}"
                    )

                for line in response.iter_lines():
                    if not line:
                        continue
                    if line.startswith("event: ping"):
                        yield {"event": "ping"}
                        continue
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if not payload:
                        continue
                    try:
                        yield json.loads(payload)
                    except json.JSONDecodeError:
                        continue