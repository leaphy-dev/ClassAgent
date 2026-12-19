import re
import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models

from .enum import UserRole
from ..managers import UserManager

class User(AbstractUser):
    """
    基础用户模型
    """

    serial = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        verbose_name="用户 UUID",
        db_column="serial",
        editable=False,
    )

    # 学工号，不是用户的唯一标识！！
    user_id = models.CharField(
        db_column="user_id",
        max_length=10,
        blank=True,
        null=False,
        unique=True,
        verbose_name="账号 ID",
    )

    role = models.CharField(
        max_length=16,
        choices=UserRole.choices,
        default=UserRole.STUDENT,
        verbose_name="UserRole"
    )

    email_notifications_enabled = models.BooleanField(
        "email notifications enabled",
        db_column="email_notifications_enabled",
        default=True,
    )

    USERNAME_FIELD = "user_id"
    REQUIRED_FIELDS = ["email"]

    objects = UserManager()

    @property
    def is_admin(self) -> bool:
        return self.role == UserRole.ADMIN or self.is_superuser

    @property
    def is_teacher(self) -> bool:
        return self.role == UserRole.TEACHER

    @property
    def is_student(self) -> bool:
        return self.role == UserRole.STUDENT

    @property
    def role_label(self) -> str:
        if self.is_admin:
            return "管理员"
        return {
            UserRole.TEACHER: "教师",
            UserRole.STUDENT: "学生",
            UserRole.GUEST: "访客",
        }.get(self.role, self.role)

    def get_full_name(self) -> str:
        first = (self.first_name or "").strip()
        last = (self.last_name or "").strip()

        if not first and not last:
            return ""
        if not last:
            return first
        if not first:
            return last

        if re.search(r"[\u3400-\u9fff]", first + last):
            return f"{last}{first}"

        return f"{first} {last}"

    def display_name(self) -> str:
        return self.get_full_name() or self.user_id

    def __str__(self) -> str:
        return self.display_name() or str(self.serial)

    def ban(self):
        if self.is_active:
            self.is_active = False
            self.save()

    def unban(self):
        if not self.is_active:
            self.is_active = True
            self.save()

    @property
    def is_banned(self) -> bool:
        return not self.is_active
