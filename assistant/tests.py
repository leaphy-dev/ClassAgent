from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings

from assistant.dify import DifyClient, DifyError
from core.services import RuntimeSettingService


class ChatRequestParsingTests(TestCase):
    def test_inputs_are_parsed_and_defaulted(self):
        from django.test import RequestFactory

        from assistant.views.api import InvalidPayload, parse_chat_request

        factory = RequestFactory()
        request = factory.post(
            "/assistant/api/stream/",
            data='{"query": "你好", "inputs": {"subject": "数学"}}',
            content_type="application/json",
        )
        payload = parse_chat_request(request)
        self.assertEqual(payload["query"], "你好")
        self.assertEqual(payload["inputs"], {"subject": "数学"})

        request = factory.post(
            "/assistant/api/stream/",
            data='{"query": "你好"}',
            content_type="application/json",
        )
        self.assertEqual(parse_chat_request(request)["inputs"], {})

        request = factory.post(
            "/assistant/api/stream/",
            data='{"query": "你好", "inputs": "bad"}',
            content_type="application/json",
        )
        with self.assertRaises(InvalidPayload):
            parse_chat_request(request)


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


class ConversationApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from django.contrib.auth import get_user_model
        from user.models.enum import UserRole

        User = get_user_model()
        cls.student = User.objects.create_user(
            user_id="chat-student",
            email="chat-student@example.com",
            password="pass12345",
            role=UserRole.STUDENT,
        )
        cls.other = User.objects.create_user(
            user_id="chat-other",
            email="chat-other@example.com",
            password="pass12345",
            role=UserRole.STUDENT,
        )

    def setUp(self):
        cache.clear()

    def test_delete_own_conversation_and_messages(self):
        from assistant.models import Conversation, Message
        from django.urls import reverse

        conversation = Conversation.objects.create(
            user=self.student,
            title="待删除对话",
        )
        Message.objects.create(
            conversation=conversation,
            role=Message.Role.USER,
            content="你好",
        )
        self.client.force_login(self.student)

        response = self.client.post(
            reverse(
                "assistant:conversation_delete",
                kwargs={"conversation_id": conversation.conversation_id},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            Conversation.objects.filter(pk=conversation.pk).exists()
        )
        self.assertFalse(
            Message.objects.filter(conversation_id=conversation.pk).exists()
        )

    def test_cannot_delete_other_users_conversation(self):
        from assistant.models import Conversation
        from django.urls import reverse

        conversation = Conversation.objects.create(
            user=self.student,
            title="别人的对话",
        )
        self.client.force_login(self.other)

        response = self.client.post(
            reverse(
                "assistant:conversation_delete",
                kwargs={"conversation_id": conversation.conversation_id},
            )
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            Conversation.objects.filter(pk=conversation.pk).exists()
        )

    def test_delete_endpoint_rejects_get(self):
        from assistant.models import Conversation
        from django.urls import reverse

        conversation = Conversation.objects.create(
            user=self.student,
            title="GET 删除",
        )
        self.client.force_login(self.student)

        response = self.client.get(
            reverse(
                "assistant:conversation_delete",
                kwargs={"conversation_id": conversation.conversation_id},
            )
        )

        self.assertEqual(response.status_code, 405)

    def test_assistant_page_and_navigation_for_all_roles(self):
        from django.contrib.auth import get_user_model
        from django.urls import reverse
        from user.models.enum import UserRole

        User = get_user_model()
        for index, role in enumerate(
            (UserRole.ADMIN, UserRole.TEACHER, UserRole.STUDENT)
        ):
            user = User.objects.create_user(
                user_id=f"chat-nav-{index}",
                email=f"chat-nav-{index}@example.com",
                password="pass12345",
                role=role,
            )
            self.client.force_login(user)

            response = self.client.get(reverse("assistant:chat"))
            self.assertEqual(response.status_code, 200)

            response = self.client.get(reverse("core:dashboard"))
            self.assertContains(response, reverse("assistant:chat"))

    def test_stream_does_not_duplicate_message_and_agent_message(self):
        import json

        from assistant.models import Conversation, Message
        from assistant.views.api import StreamView
        from django.urls import reverse

        captured = {}

        class FakeClient:
            def __init__(self):
                pass

            def stream(
                self,
                *,
                query,
                user,
                conversation_id="",
                inputs=None,
            ):
                captured["query"] = query
                captured["inputs"] = inputs
                yield {
                    "event": "agent_message",
                    "answer": "你好",
                    "conversation_id": "dify-conv-1",
                }
                yield {
                    "event": "message",
                    "answer": "你好",
                    "conversation_id": "dify-conv-1",
                }
                yield {
                    "event": "message_end",
                    "message_id": "dify-msg-1",
                    "metadata": {
                        "usage": {
                            "prompt_tokens": 3,
                            "completion_tokens": 5,
                        }
                    },
                }

        self.client.force_login(self.student)
        with patch.object(StreamView, "client_class", FakeClient):
            response = self.client.post(
                reverse("assistant:stream"),
                data=json.dumps({"query": "你好"}),
                content_type="application/json",
            )
            body = b"".join(response.streaming_content).decode("utf-8")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(body.count('"text": "你好"'), 1)
        conversation = Conversation.objects.get(user=self.student)
        self.assertEqual(conversation.dify_conversation_id, "dify-conv-1")
        self.assertTrue(
            captured["query"].startswith("[CLASSAGENT_CONTEXT]\n")
        )
        self.assertTrue(captured["query"].endswith("\n\n你好"))
        self.assertIn(
            "classagent_user_token=",
            captured["query"],
        )
        self.assertIn(
            "classagent_user_token",
            captured["inputs"],
        )
        user_message = Message.objects.get(
            conversation=conversation,
            role=Message.Role.USER,
        )
        self.assertEqual(user_message.content, "你好")
        assistant = Message.objects.get(
            conversation=conversation,
            role=Message.Role.ASSISTANT,
        )
        self.assertEqual(assistant.content, "你好")
        self.assertEqual(assistant.prompt_tokens, 3)
        self.assertEqual(assistant.completion_tokens, 5)
