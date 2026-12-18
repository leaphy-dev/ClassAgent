import json

import httpx
from django.conf import settings

from core.services import RuntimeSettingService
from core.settings_registry import DIFY_CHATFLOW, DIFY_WORKFLOWS


class DifyError(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


class DifyClient:
    """Dify 客户端，按用途管理 API 地址与密钥。"""

    def __init__(self, purpose="chatflow"):
        if not RuntimeSettingService().get("dify.enabled"):
            raise DifyError("disabled", "智能体已关闭")

        self.purpose = purpose or "chatflow"
        self.timeout = httpx.Timeout(connect=10, read=120, write=30, pool=10)

        if self.purpose == "chatflow":
            self.api_base_setting = DIFY_CHATFLOW["api_base_setting"]
            self.api_key_setting = DIFY_CHATFLOW["api_key_setting"]
            base = (
                RuntimeSettingService().get(self.api_base_setting)
                or getattr(settings, "DIFY_API_BASE", "")
            )
            key = (
                getattr(settings, "DIFY_API_KEY", "")
                or RuntimeSettingService().get(self.api_key_setting)
            )
        else:
            workflow = DIFY_WORKFLOWS.get(self.purpose)
            if workflow is None:
                raise DifyError(
                    "unknown_workflow",
                    f"未知工作流用途：{self.purpose}",
                )
            self.api_base_setting = workflow["api_base_setting"]
            self.api_key_setting = workflow["api_key_setting"]
            base = (
                RuntimeSettingService().get(self.api_base_setting)
                or RuntimeSettingService().get(
                    DIFY_CHATFLOW["api_base_setting"]
                )
                or getattr(settings, "DIFY_API_BASE", "")
            )
            key = RuntimeSettingService().get(self.api_key_setting)

        self.base = str(base or "").strip().rstrip("/")
        self.key = str(key or "").strip()
        if not self.base or not self.key:
            label = (
                DIFY_CHATFLOW["label"]
                if self.purpose == "chatflow"
                else DIFY_WORKFLOWS[self.purpose]["label"]
            )
            raise DifyError(
                "not_configured",
                f"{label} API 地址或 API Key 未配置",
            )

    @classmethod
    def for_workflow(cls, purpose):
        if purpose not in DIFY_WORKFLOWS:
            raise DifyError("unknown_workflow", f"未知工作流用途：{purpose}")
        return cls(purpose=purpose)

    def run_workflow(self, *, inputs, user):
        body = {
            "inputs": inputs or {},
            "response_mode": "blocking",
            "user": user,
        }
        headers = {
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
        }
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                f"{self.base}/workflows/run",
                headers=headers,
                json=body,
            )
            if response.status_code >= 400:
                detail = response.text[:300]
                raise DifyError(
                    "upstream_http",
                    f"{response.status_code}: {detail}",
                )
            try:
                payload = response.json()
            except ValueError as exc:
                raise DifyError(
                    "invalid_response",
                    "Dify 返回内容不是合法 JSON",
                ) from exc

        if not isinstance(payload, dict):
            raise DifyError("invalid_response", "Dify 返回格式无效")

        data = payload.get("data")
        if not isinstance(data, dict):
            message = payload.get("message") or payload.get("code")
            if message:
                raise DifyError("upstream_error", str(message))
            raise DifyError("invalid_response", "Dify 返回缺少 data")

        if data.get("error"):
            raise DifyError("upstream_error", str(data["error"]))

        outputs = data.get("outputs")
        if not isinstance(outputs, dict):
            raise DifyError("invalid_response", "工作流未返回输出结果")
        return outputs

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
