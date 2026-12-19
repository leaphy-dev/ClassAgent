from django.core.cache import cache
from django.core.mail import EmailMultiAlternatives
from django.core.mail.backends.smtp import EmailBackend
from django.template.loader import render_to_string
from django.utils import timezone

from .models import RuntimeSetting
from .settings_registry import CACHE_PREFIX, SETTINGS


_MISSING = object()


class RuntimeSettingService:
    """全局运行配置的读写入口（单例）。"""

    _instance = None
    CACHE_TIMEOUT = 300

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def get(self, key):
        definition = SETTINGS.get(key)
        if definition is None:
            raise KeyError(f"Unknown runtime setting: {key}")

        cache_key = f"{CACHE_PREFIX}{key}"
        cached = cache.get(cache_key, _MISSING)
        if cached is not _MISSING:
            return cached

        row = RuntimeSetting.objects.filter(pk=key).first()
        value = definition.default if row is None else row.value
        value = self._normalize(definition, value)
        cache.set(cache_key, value, self.CACHE_TIMEOUT)
        return value

    def set(self, key, value, *, actor=None):
        definition = SETTINGS.get(key)
        if definition is None:
            raise KeyError(f"Unknown runtime setting: {key}")

        value = self._normalize(definition, value)

        RuntimeSetting.objects.update_or_create(
            pk=key,
            defaults={
                "group": definition.group,
                "value": value,
                "is_secret": definition.kind == "secret",
                "updated_by": actor,
            },
        )

        cache.delete(f"{CACHE_PREFIX}{key}")
        return value

    def get_group(self, group):
        return {
            key: self.get(key)
            for key, definition in SETTINGS.items()
            if definition.group == group
        }

    def all(self):
        return {key: self.get(key) for key in SETTINGS}

    @staticmethod
    def _normalize(definition, value):
        if definition.kind == "bool":
            if isinstance(value, str):
                return value.strip().lower() in {"1", "true", "yes", "on"}
            return bool(value)

        if value is None:
            return ""

        return str(value).strip()


class EmailNotConfigured(Exception):
    pass


class EmailService:
    """Render and send HTML emails from RuntimeSetting."""

    @classmethod
    def is_configured(cls):
        return bool(
            RuntimeSettingService().get("email.enabled")
            and str(
                RuntimeSettingService().get("email.host") or ""
            ).strip()
            and str(
                RuntimeSettingService().get("email.from_email")
                or RuntimeSettingService().get("email.username")
                or ""
            ).strip()
        )

    @classmethod
    def _connection(cls):
        host = str(RuntimeSettingService().get("email.host") or "").strip()
        from_email = str(
            RuntimeSettingService().get("email.from_email")
            or RuntimeSettingService().get("email.username")
            or ""
        ).strip()
        if not host:
            raise EmailNotConfigured("请先配置并保存 SMTP 服务器。")
        if not from_email:
            raise EmailNotConfigured("请先配置并保存发件人地址。")

        port = int(str(RuntimeSettingService().get("email.port")) or 587)
        use_ssl = port == 465 # 除非是标准ssl
        use_tls = bool(RuntimeSettingService().get("email.use_tls")) and not use_ssl
        username = str(RuntimeSettingService().get("email.username") or "")
        password = str(RuntimeSettingService().get("email.password") or "")

        connection = EmailBackend(
            alias="classagent_runtime",
            host=host,
            port=port,
            username=username,
            password=password,
            use_tls=use_tls,
            use_ssl=use_ssl,
            timeout=10,
        )
        return connection, from_email

    @classmethod
    def send_html(cls, *, to_email, subject, heading, content, meta="", **extra):
        connection, from_email = cls._connection()
        context = {
            "heading": heading,
            "content": content,
            "meta": meta,
            **extra,
        }
        html = render_to_string("email/message.html", context)
        message = EmailMultiAlternatives(
            subject=subject,
            body=content,
            from_email=from_email,
            to=[to_email],
        )
        message.attach_alternative(html, "text/html")
        connection.send_messages([message])

    @classmethod
    def send_test(cls, to_email):
        now = timezone.localtime().strftime("%Y-%m-%d %H:%M:%S")
        cls.send_html(
            to_email=to_email,
            subject="ClassAgent 测试邮件",
            heading="邮箱服务器测试",
            content="这是一封来自 ClassAgent 的测试邮件，说明邮箱服务器配置已可用。",
            meta=f"发送时间：{now}",
        )
