import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone

# Create your models here.
class Conversation(models.Model):
    conversation_id=models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        db_column="conversation_id",
        unique=True,
        editable=False,
        verbose_name="会话ID",
    )

    user=models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversations",
        verbose_name="users",
    )

    dify_conversation_id=models.CharField(
        verbose_name="difyconversationid",
        max_length=64,
        blank=True,
        db_index=True,
    )

    title=models.CharField(
        verbose_name="title",
        max_length=120,
        blank=True,
    )

    last_message_at=models.DateTimeField(
        verbose_name="lastmessageat",
        default=timezone.now,
        db_index=True,
    )

    created_at=models.DateTimeField(
        verbose_name="createdat",
        auto_now_add=True,
    )


    class Meta:
        verbose_name="conversation"
        ordering=["-last_message_at"]

    def __str__(self):
        return self.title or str(self.conversation_id)


class Message(models.Model):

    class Role(models.TextChoices):
        USER = "user", "用户"
        ASSISTANT = "assistant", "助手"

    class Status(models.TextChoices):
        STREAMING = "streaming", "生成中"
        DONE = "done", "完成"
        STOPPED = "stopped", "已停止"
        ERROR = "error", "失败"

    message_id = models.BigAutoField(
        primary_key=True
    )    

    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
        verbose_name="对话",
    )

    role=models.CharField(
        verbose_name="role",
        max_length=16,
        choices=Role.choices,
    )

    content=models.TextField(
        verbose_name="content",
        blank=True,
    )

    status=models.CharField(
        verbose_name="status",
        max_length=16,
        choices=Status.choices,
        default=Status.DONE,
    )

    dify_message_id=models.CharField(
        verbose_name="difymessageid", 
        max_length=64,
        blank=True
    )
    
    task_id=models.CharField(
        verbose_name="taskid",
        max_length=64, 
        blank=True
    )
    
    error_code=models.CharField(
        verbose_name="错误码", 
        max_length=64, 
        blank=True
    )
    
    prompt_tokens=models.PositiveIntegerField(
        verbose_name="prompttokens", 
        default=0
    )
    
    completion_tokens=models.PositiveIntegerField(
        verbose_name="completiontokens", 
        default=0
    )
    
    latency_ms=models.PositiveIntegerField(
        verbose_name="latencyms", 
        default=0
    )
    
    created_at=models.DateTimeField(
        verbose_name="createdat", 
        auto_now_add=True
    )

    class Meta:
        verbose_name="message",
        verbose_name_plural="message",
        ordering=["created_at"]

    def __str__(self):
        return f"{self.role}:{self.content[:20]}"
