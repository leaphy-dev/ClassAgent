import uuid

from django.conf import settings
from django.core.cache import cache
from django.db import models
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .settings_registry import CACHE_PREFIX


class RuntimeSetting(models.Model):
    key = models.CharField(max_length=100, primary_key=True)
    group = models.CharField(max_length=50, default="general", db_index=True)
    value = models.JSONField(default=dict, blank=True)
    is_secret = models.BooleanField(default=False)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="updated_runtime_settings",
    )
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["key"]

    def __str__(self):
        return self.key


@receiver(post_save, sender=RuntimeSetting)
@receiver(post_delete, sender=RuntimeSetting)
def clear_runtime_setting_cache(sender, instance, **kwargs):
    cache.delete(f"{CACHE_PREFIX}{instance.key}")


class AISuggestionLog(models.Model):
    class Kind(models.TextChoices):
        ASSIGNMENT_GENERATE = "assignment_generate", "AI 出题"
        SUBMISSION_GRADE = "submission_grade", "AI 批改"

    serial = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        db_column="serial",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="ai_suggestion_logs",
    )
    kind = models.CharField(
        max_length=32,
        choices=Kind.choices,
        db_index=True,
    )
    accepted = models.BooleanField(default=False)
    accepted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "AI suggestion log"
        verbose_name_plural = "AI suggestion logs"

    def __str__(self):
        return f"{self.kind} - {'accepted' if self.accepted else 'pending'}"
