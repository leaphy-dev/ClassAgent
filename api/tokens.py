import uuid

from django.contrib.auth import get_user_model
from django.core import signing


class UserTokenError(Exception):
    """Base error for signed API user tokens."""


class InvalidUserToken(UserTokenError):
    pass


class ExpiredUserToken(UserTokenError):
    pass


class InactiveTokenUser(UserTokenError):
    pass


class UserTokenService:
    """Short-lived signed user token for delegated read-only access."""

    SALT = "classagent.api.user_token"
    TTL_SECONDS = 600

    @classmethod
    def issue(cls, user):
        payload = {
            "user_serial": str(user.serial),
            "scope": "read",
        }
        return signing.dumps(
            payload,
            salt=cls.SALT,
            compress=True,
        )

    @classmethod
    def verify(cls, raw):
        try:
            payload = signing.loads(
                raw,
                salt=cls.SALT,
                max_age=cls.TTL_SECONDS,
            )
        except signing.SignatureExpired as exc:
            raise ExpiredUserToken("用户令牌已过期") from exc
        except signing.BadSignature as exc:
            raise InvalidUserToken("无效的用户令牌") from exc

        if not isinstance(payload, dict):
            raise InvalidUserToken("无效的用户令牌")

        try:
            serial = uuid.UUID(str(payload.get("user_serial") or ""))
        except (TypeError, ValueError) as exc:
            raise InvalidUserToken("无效的用户令牌") from exc

        User = get_user_model()
        user = User.objects.filter(serial=serial).first()
        if user is None:
            raise InvalidUserToken("用户不存在")
        if not user.is_active:
            raise InactiveTokenUser("用户已停用")
        return user
