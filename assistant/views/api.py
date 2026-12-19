import json
import uuid
import time

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, StreamingHttpResponse
from django.views.decorators.http import require_POST

from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View

from ..models import Conversation,Message
from django.utils import timezone

from assistant.dify import DifyClient, DifyError
from api.tokens import UserTokenService

MAX_HISTORY = 50

class InvalidPayload(Exception):
    """无效负载异常类"""


def parse_chat_request(request) -> dict:
        if not request.content_type.startswith("application/json"):
            raise InvalidPayload("Content-type必须是applecation/json")
        try:
            data=json.loads(request.body.decode("utf-8")or"{}")
        except(UnicodeDecodeError,json.JSONDecodeError) as exc:
            raise InvalidPayload("请求体非合法JSON") from exc

        if not isinstance(data,dict):
            raise InvalidPayload("请求体必须是JSON")
        query=(data.get("query")or"").strip()

        if not query:
            raise InvalidPayload("问题不能为空")
        
        if len(query)>20000:
            raise InvalidPayload("问题最多20000字")

        inputs = data.get("inputs")
        if inputs is None:
            inputs = {}
        if not isinstance(inputs, dict):
            raise InvalidPayload("inputs 必须是 JSON 对象")

        raw_id=data.get("conversation_id")
        conversation_id=None

        if raw_id not in (None,"",0):
            try:
                conversation_id=uuid.UUID(str(raw_id))

            except(TypeError,ValueError) as exc:
                raise InvalidPayload("conversation_id必须是整数")from exc
            
        return {"query": query,
                "conversation_id": conversation_id,
                "inputs": inputs}


def get_conversation(user, conversation_id):
    if conversation_id is None:
        return None
    return Conversation.objects.filter(
        conversation_id=conversation_id, user=user
    ).first()

def get_conversations(user):
    """某个用户的全部会话，最近说话的排前面。"""
    return Conversation.objects.filter(user=user).order_by("-last_message_at")


def _sse(name, data):
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
    
class StreamView(LoginRequiredMixin, View):
    # 类属性只保存工厂/类型，真正的客户端实例按请求创建在当前视图实例上。
    client_class = DifyClient

    def _stream(self, request, conversation, assistant, query, inputs):
        client = self.client
        started = time.monotonic()
        dify_user = f"ca-{request.user.pk}" # 使用主键
        buffer = []
        usage = {}
        state = {"finished": False}

        def finish(status, code=""):
            if state["finished"]:
                return
            state["finished"] = True
            assistant.content = "".join(buffer)
            assistant.status = status
            assistant.error_code = code
            if usage:
                assistant.prompt_tokens = int(usage.get("prompt_tokens") or 0)
                assistant.completion_tokens = int(usage.get("completion_tokens") or 0)
            assistant.latency_ms = int((time.monotonic() - started) * 1000)
            assistant.save()

        def generate():
            nonlocal usage
            answer_event_kind = None
            try:
                yield _sse("meta", {
                    "conversation_id": str(conversation.conversation_id),
                    "message_id": assistant.message_id,
                })

                for event in client.stream(
                    query=query,
                    user=dify_user,
                    conversation_id=conversation.dify_conversation_id,
                    inputs=inputs,
                ):
                    kind = event.get("event")

                    if event.get("conversation_id") and not conversation.dify_conversation_id:
                        conversation.dify_conversation_id = event["conversation_id"]
                        conversation.save(update_fields=["dify_conversation_id"])

                    if event.get("task_id") and not assistant.task_id:
                        assistant.task_id = event["task_id"]
                        assistant.save(update_fields=["task_id"])

                    if kind in ("message", "agent_message"):
                        text = event.get("answer") or ""
                        if text:
                            if answer_event_kind is None:
                                answer_event_kind = kind
                            elif kind != answer_event_kind:
                                continue
                            buffer.append(text)
                            yield _sse("delta", {"text": text})

                    elif kind == "message_end":
                        if not buffer:
                            finish(Message.Status.ERROR, "empty_answer")
                            yield _sse("error", {"code": "empty_answer",
                                                 "message": "模型没有返回内容"})
                            break
                        usage = (event.get("metadata") or {}).get("usage") or {}
                        assistant.dify_message_id = event.get("message_id") or ""
                        finish(Message.Status.DONE)
                        yield _sse("done", {"message_id": assistant.message_id,
                                            "latency_ms": assistant.latency_ms})
                        break

                    elif kind == "workflow_finished":
                        data = event.get("data") or {}
                        if data.get("status") == "failed" or data.get("error"):
                            raise DifyError(
                                "workflow_failed",
                                str(data.get("error") or "工作流执行失败")[:200],
                            )
                        if not buffer and isinstance(data.get("outputs"), dict):
                            outputs = data["outputs"]
                            for value in outputs.values():
                                if isinstance(value, str) and value.strip():
                                    buffer.append(value)
                                    yield _sse("delta", {"text": value})
                                    break
                        if not state["finished"] and buffer:
                            finish(Message.Status.DONE)
                            yield _sse("done", {
                                "message_id": assistant.message_id,
                                "latency_ms": assistant.latency_ms,
                            })

                    elif kind == "error":
                        raise DifyError(event.get("code") or "upstream_error",
                                        event.get("message") or "生成失败")

                    elif kind == "ping":
                        yield ": ping\n\n"

                if not state["finished"]:
                    if buffer:
                        finish(Message.Status.DONE)
                        yield _sse("done", {
                            "message_id": assistant.message_id,
                            "latency_ms": assistant.latency_ms,
                        })
                    else:
                        finish(Message.Status.ERROR, "empty_answer")
                        yield _sse("error", {
                            "code": "empty_answer",
                            "message": "模型没有返回内容",
                        })

            except GeneratorExit:
                finish(Message.Status.STOPPED)
                raise
            except Exception as exc:
                finish(Message.Status.ERROR, getattr(exc, "code", "exception"))
                yield _sse("error", {"code": getattr(exc, "code", "exception"),
                                     "message": str(exc)[:200]})
            finally:
                finish(Message.Status.STOPPED)

        response = StreamingHttpResponse(
            generate(), content_type="text/event-stream; charset=utf-8"
        )
        response["Cache-Control"] = "no-cache, no-store"
        response["X-Accel-Buffering"] = "no"
        return response


    def post (self,request):
        try:
            payload=parse_chat_request(request)
            status=200

            conversation=get_conversation(request.user,payload["conversation_id"])
            
            if payload["conversation_id"]and conversation is None:
                payload={"detail":"会话不存在"}
                status=404

            else:
                if conversation is None:
                    conversation=Conversation.objects.create(
                        user=request.user,
                        title=payload["query"][:30],
                    )

                Message.objects.create(
                    conversation=conversation,
                    role=Message.Role.USER,
                    content=payload["query"],
                )

                assistant = Message.objects.create(
                    conversation=conversation,
                    role=Message.Role.ASSISTANT,
                    status=Message.Status.STREAMING,
                )

                conversation.last_message_at = timezone.now()
                conversation.save(update_fields=["last_message_at"])

                try:
                    self.client = self.client_class()
                except DifyError as exc:
                    assistant.status = Message.Status.ERROR
                    assistant.error_code = exc.code
                    assistant.save(update_fields=["status", "error_code"])
                    detail = (
                        "智能体已关闭，请联系管理员"
                        if exc.code == "disabled"
                        else "智能体未配置，请联系管理员"
                    )
                    return JsonResponse(
                        {"detail": detail},
                        status=503,
                        json_dumps_params={"ensure_ascii": False},
                    )

                query = payload["query"]
                user_token = UserTokenService.issue(request.user)
                inputs = {
                    **payload["inputs"],
                    "classagent_user_token": user_token,
                }
                dify_query = (
                    "[CLASSAGENT_CONTEXT]\n"
                    f"classagent_user_token={user_token}\n"
                    "[/CLASSAGENT_CONTEXT]\n\n"
                    f"{query}"
                )
                return self._stream(
                    request,
                    conversation,
                    assistant,
                    dify_query,
                    inputs,
                )


        except InvalidPayload as e:
            payload={
                "detail": str(e)
            }
            status=400

        except Exception as e:
            payload={
                "detail": str(e)
            }
            status=500

        return JsonResponse(
            payload,
            json_dumps_params={"ensure_ascii": False},
            status=status,
        )


class ConversationListView(LoginRequiredMixin, View):
    """GET /assistant/api/conversations/ —— 当前用户的会话列表。"""

    def get(self, request):
        conversations = Conversation.objects.filter(user=request.user)[:MAX_HISTORY]
        return JsonResponse({
            "results": [
                {
                    "conversation_id": str(c.conversation_id),
                    "title": c.title or "新对话",
                    "last_message_at": c.last_message_at.isoformat(),
                }
                for c in conversations
            ]
        })


class ConversationDeleteView(LoginRequiredMixin, View):
    """DELETE/POST /assistant/api/conversations/<uuid>/delete/"""

    def post(self, request, conversation_id):
        return self._delete(request, conversation_id)

    def delete(self, request, conversation_id):
        return self._delete(request, conversation_id)

    @staticmethod
    def _delete(request, conversation_id):
        conversation = Conversation.objects.filter(
            conversation_id=conversation_id,
            user=request.user,
        ).first()
        if conversation is None:
            return JsonResponse({"detail": "会话不存在"}, status=404)

        conversation.delete()
        return JsonResponse(
            {
                "deleted": True,
                "conversation_id": str(conversation_id),
            }
        )


class MessageListView(LoginRequiredMixin, View):
    """GET /assistant/api/conversations/<uuid>/messages/ —— 某个会话的消息。"""

    def get(self, request, conversation_id):
        conversation = Conversation.objects.filter(
            conversation_id=conversation_id, user=request.user
        ).first()

        if conversation is None:
            return JsonResponse({"detail": "会话不存在"}, status=404)

        return JsonResponse({
            "results": [
                {
                    "message_id": m.message_id,
                    "role": m.role,
                    "content": m.content,
                    "status": m.status,
                    "created_at": m.created_at.isoformat(),
                }
                for m in conversation.messages.all()
            ]
        })