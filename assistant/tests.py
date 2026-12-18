from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings

from assistant.dify import DifyClient, DifyError
from core.services import RuntimeSettingService


class DifyClientTests(TestCase):
    def setUp(self):
        cache.clear()

    @override_settings(DIFY_API_BASE="", DIFY_API_KEY="")
    def test_disabled_setting_blocks_client(self):
        RuntimeSettingService().set("dify.enabled", False)

        with self.assertRaises(DifyError) as context:
            DifyClient()

        self.assertEqual(context.exception.code, "disabled")

    @override_settings(DIFY_API_BASE="", DIFY_API_KEY="")
    def test_reads_runtime_settings(self):
        RuntimeSettingService().set("dify.enabled", True)
        RuntimeSettingService().set("dify.chatflow.api_base", "https://dify.example.com/v1")
        RuntimeSettingService().set("dify.chatflow.api_key", "runtime-key")

        client = DifyClient()

        self.assertEqual(client.base, "https://dify.example.com/v1")
        self.assertEqual(client.key, "runtime-key")

    @override_settings(
        DIFY_API_BASE="https://env.example.com/v1",
        DIFY_API_KEY="env-key",
    )
    def test_env_fallback(self):
        RuntimeSettingService().set("dify.enabled", True)

        client = DifyClient()

        self.assertEqual(client.base, "https://env.example.com/v1")
        self.assertEqual(client.key, "env-key")

    @override_settings(DIFY_API_BASE="", DIFY_API_KEY="")
    def test_each_purpose_has_independent_key_and_base(self):
        RuntimeSettingService().set("dify.enabled", True)
        RuntimeSettingService().set(
            "dify.chatflow.api_base",
            "https://chat.example.com/v1",
        )
        RuntimeSettingService().set("dify.chatflow.api_key", "chat-key")
        RuntimeSettingService().set(
            "dify.workflow.assignment_generate.api_base",
            "https://generate.example.com/v1",
        )
        RuntimeSettingService().set(
            "dify.workflow.assignment_generate.api_key",
            "generate-key",
        )
        RuntimeSettingService().set(
            "dify.workflow.assignment_grade.api_key",
            "grade-key",
        )

        chat_client = DifyClient()
        generate_client = DifyClient.for_workflow("assignment_generate")
        grade_client = DifyClient.for_workflow("assignment_grade")

        self.assertEqual(chat_client.base, "https://chat.example.com/v1")
        self.assertEqual(chat_client.key, "chat-key")
        self.assertEqual(
            generate_client.base,
            "https://generate.example.com/v1",
        )
        self.assertEqual(generate_client.key, "generate-key")
        self.assertEqual(grade_client.base, "https://chat.example.com/v1")
        self.assertEqual(grade_client.key, "grade-key")

    @override_settings(DIFY_API_BASE="", DIFY_API_KEY="")
    def test_workflow_client_requires_purpose_key(self):
        RuntimeSettingService().set("dify.enabled", True)
        RuntimeSettingService().set("dify.chatflow.api_base", "https://dify.example.com/v1")

        with self.assertRaises(DifyError) as context:
            DifyClient.for_workflow("assignment_generate")

        self.assertEqual(context.exception.code, "not_configured")

    @override_settings(DIFY_API_BASE="", DIFY_API_KEY="")
    def test_workflow_client_uses_purpose_settings_with_base_fallback(self):
        RuntimeSettingService().set("dify.enabled", True)
        RuntimeSettingService().set("dify.chatflow.api_base", "https://dify.example.com/v1")
        RuntimeSettingService().set(
            "dify.workflow.assignment_generate.api_key",
            "workflow-key",
        )

        client = DifyClient.for_workflow("assignment_generate")

        self.assertEqual(client.base, "https://dify.example.com/v1")
        self.assertEqual(client.key, "workflow-key")

    @override_settings(DIFY_API_BASE="", DIFY_API_KEY="")
    def test_run_workflow_posts_to_workflow_endpoint(self):
        RuntimeSettingService().set("dify.enabled", True)
        RuntimeSettingService().set(
            "dify.workflow.assignment_generate.api_base",
            "https://workflow.example.com/v1",
        )
        RuntimeSettingService().set(
            "dify.workflow.assignment_generate.api_key",
            "workflow-key",
        )

        captured = {}

        class FakeResponse:
            status_code = 200
            text = ""

            def json(self):
                return {
                    "data": {
                        "status": "succeeded",
                        "outputs": {"title": "生成标题", "content": "生成题目"},
                    }
                }

        class FakeHttpClient:
            def __init__(self, timeout=None):
                self.timeout = timeout

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def post(self, url, headers=None, json=None):
                captured["url"] = url
                captured["headers"] = headers
                captured["json"] = json
                return FakeResponse()

        client = DifyClient.for_workflow("assignment_generate")

        with patch("assistant.dify.httpx.Client", FakeHttpClient):
            outputs = client.run_workflow(
                inputs={"requirement": "出一道题"},
                user="ca-test",
            )

        self.assertEqual(outputs["title"], "生成标题")
        self.assertEqual(outputs["content"], "生成题目")
        self.assertEqual(
            captured["url"],
            "https://workflow.example.com/v1/workflows/run",
        )
        self.assertEqual(
            captured["headers"]["Authorization"],
            "Bearer workflow-key",
        )
        self.assertEqual(captured["json"]["response_mode"], "blocking")
        self.assertEqual(captured["json"]["user"], "ca-test")
        self.assertEqual(
            captured["json"]["inputs"],
            {"requirement": "出一道题"},
        )

    @override_settings(DIFY_API_BASE="", DIFY_API_KEY="")
    def test_run_workflow_raises_on_upstream_error(self):
        RuntimeSettingService().set("dify.enabled", True)
        RuntimeSettingService().set(
            "dify.workflow.assignment_generate.api_base",
            "https://workflow.example.com/v1",
        )
        RuntimeSettingService().set(
            "dify.workflow.assignment_generate.api_key",
            "workflow-key",
        )

        class FakeResponse:
            status_code = 500
            text = "upstream failed"

        class FakeHttpClient:
            def __init__(self, timeout=None):
                pass

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def post(self, url, headers=None, json=None):
                return FakeResponse()

        client = DifyClient.for_workflow("assignment_generate")

        with patch("assistant.dify.httpx.Client", FakeHttpClient):
            with self.assertRaises(DifyError) as context:
                client.run_workflow(inputs={}, user="ca-test")

        self.assertEqual(context.exception.code, "upstream_http")
