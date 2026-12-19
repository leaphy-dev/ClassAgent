import logging
from decimal import Decimal, InvalidOperation

from classroom.models import Enrollment

from .services import EmailService, RuntimeSettingService

logger = logging.getLogger(__name__)


class AssignmentNotificationService:
    """Send assignment-related email notifications to students."""

    @staticmethod
    def build_action_url(request, path):
        base_url = str(
            RuntimeSettingService().get("site.base_url") or ""
        ).strip().rstrip("/")
        if base_url:
            return f"{base_url}{path}"
        return request.build_absolute_uri(path)

    @staticmethod
    def _student_name(user):
        return user.display_name() or user.user_id

    @staticmethod
    def _format_score(value):
        try:
            return f"{Decimal(str(value)):.2f}"
        except (InvalidOperation, TypeError, ValueError):
            return str(value)

    @staticmethod
    def _is_recipient_ready(user):
        return bool(
            user
            and user.is_active
            and user.email
            and user.email_notifications_enabled
        )

    @staticmethod
    def _send(
        *,
        student,
        subject,
        heading,
        content,
        meta,
        action_url,
        action_label,
    ):
        if not EmailService.is_configured():
            return False
        try:
            EmailService.send_html(
                to_email=student.email,
                subject=subject,
                heading=heading,
                content=content,
                meta=meta,
                action_url=action_url,
                action_label=action_label,
            )
            return True
        except Exception:
            logger.exception(
                "Failed to send assignment email notification to %s",
                student.user_id,
            )
            return False

    @classmethod
    def notify_assignment_published(cls, assignment, action_url):
        if not EmailService.is_configured():
            return 0

        classroom = assignment.classroom
        enrollments = (
            Enrollment.objects
            .filter(
                classroom=classroom,
                student__is_active=True,
                student__email_notifications_enabled=True,
            )
            .exclude(student__email="")
            .select_related("student")
        )
        sent = 0
        for enrollment in enrollments:
            student = enrollment.student
            success = cls._send(
                student=student,
                subject=f"新作业通知：{assignment.title}",
                heading="新作业已布置",
                content=(
                    f"{cls._student_name(student)}，"
                    f"{classroom.name} 已布置作业「{assignment.title}」，"
                    "请及时完成。"
                ),
                meta=(
                    f"班级：{classroom.name} · "
                    f"满分：{assignment.full_score}"
                ),
                action_url=action_url,
                action_label="查看作业",
            )
            if success:
                sent += 1
        return sent

    @classmethod
    def notify_submission_graded(cls, assignment, submission, action_url):
        student = submission.student
        if not cls._is_recipient_ready(student):
            return False

        classroom = assignment.classroom
        return cls._send(
            student=student,
            subject=f"作业已批改：{assignment.title}",
            heading="作业批改完成",
            content=(
                f"你的作业「{assignment.title}」已批改，"
                f"得分 {cls._format_score(submission.score)}。"
                f"评语：{submission.feedback or '暂无评语'}"
            ),
            meta=(
                f"班级：{classroom.name} · "
                f"满分：{assignment.full_score}"
            ),
            action_url=action_url,
            action_label="查看批改结果",
        )

    @classmethod
    def notify_submission_returned(cls, assignment, submission, action_url):
        student = submission.student
        if not cls._is_recipient_ready(student):
            return False

        classroom = assignment.classroom
        return cls._send(
            student=student,
            subject=f"作业被打回：{assignment.title}",
            heading="作业需要修改",
            content=(
                f"你的作业「{assignment.title}」已被打回，"
                "请修改后重新提交。"
                f"打回原因：{submission.return_reason or '请按老师要求修改'}"
            ),
            meta=(
                f"班级：{classroom.name} · "
                f"满分：{assignment.full_score}"
            ),
            action_url=action_url,
            action_label="查看作业",
        )
