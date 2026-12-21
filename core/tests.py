import uuid

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from classroom.models import Assignment, Classroom, Enrollment, Submission, Teaching
from core.models import AISuggestionLog, RuntimeSetting
from core.services import RuntimeSettingService
from user.models.enum import UserRole

User = get_user_model()


class ManagementPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(
            user_id="admin-mgmt",
            email="admin-mgmt@example.com",
            password="pass12345",
            role=UserRole.ADMIN,
        )
        cls.teacher = User.objects.create_user(
            user_id="teacher-mgmt",
            email="teacher-mgmt@example.com",
            password="pass12345",
            role=UserRole.TEACHER,
        )
        cls.student = User.objects.create_user(
            user_id="student-mgmt",
            email="student-mgmt@example.com",
            password="pass12345",
            role=UserRole.STUDENT,
        )

    def setUp(self):
        cache.clear()

    def test_student_uses_unified_classes_route(self):
        self.client.force_login(self.student)

        response = self.client.get(reverse("core:classes"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "班级列表")

    def test_admin_can_open_management_pages(self):
        self.client.force_login(self.admin)

        for name in ("core:classes", "core:class_create", "core:users", "core:user_create"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200, name)

    def test_create_class(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("core:class_create"),
            {
                "name": "测试教学班",
                "subject": "数学",
                "term": "2026-秋",
            },
        )

        self.assertEqual(response.status_code, 302)

        classroom = Classroom.objects.get(name="测试教学班")
        self.assertIsNotNone(classroom.serial)
        self.assertEqual(classroom.created_by, self.admin)

    def test_add_and_remove_members(self):
        self.client.force_login(self.admin)
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="成员测试班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        url = reverse("core:class_members", kwargs={"serial": classroom.serial})

        response = self.client.post(
            url,
            {"action": "add_teachers", "members": [self.teacher.pk]},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Teaching.objects.filter(
                classroom=classroom,
                teacher=self.teacher,
            ).exists()
        )

        response = self.client.post(
            url,
            {"action": "add_students", "members": [self.student.pk]},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Enrollment.objects.filter(
                classroom=classroom,
                student=self.student,
            ).exists()
        )

        response = self.client.post(
            url,
            {"action": "remove_teachers", "member_id": self.teacher.pk},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            Teaching.objects.filter(
                classroom=classroom,
                teacher=self.teacher,
            ).exists()
        )

        response = self.client.post(
            url,
            {"action": "remove_students", "member_id": self.student.pk},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            Enrollment.objects.filter(
                classroom=classroom,
                student=self.student,
            ).exists()
        )

    def test_create_user(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("core:user_create"),
            {
                "user_id": "created01",
                "email": "created01@example.com",
                "first_name": "新",
                "last_name": "同学",
                "role": UserRole.STUDENT,
                "is_active": "on",
                "password1": "pass12345",
                "password2": "pass12345",
            },
        )

        self.assertEqual(response.status_code, 302)

        user = User.objects.get(user_id="created01")
        self.assertEqual(user.username, "created01")
        self.assertTrue(user.check_password("pass12345"))
        self.assertEqual(user.role, UserRole.STUDENT)

    def test_update_user(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("core:user_edit", kwargs={"pk": self.student.pk}),
            {
                "email": "student-mgmt@example.com",
                "first_name": "更新后",
                "last_name": "同学",
                "role": UserRole.TEACHER,
                "is_active": "on",
                "new_password1": "",
                "new_password2": "",
            },
        )

        self.assertEqual(response.status_code, 302)

        self.student.refresh_from_db()
        self.assertEqual(self.student.first_name, "更新后")
        self.assertEqual(self.student.role, UserRole.TEACHER)

    def test_admin_cannot_deactivate_self(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("core:user_edit", kwargs={"pk": self.admin.pk}),
            {
                "email": self.admin.email,
                "first_name": self.admin.first_name,
                "last_name": self.admin.last_name,
                "role": self.admin.role,
            },
        )

        self.assertEqual(response.status_code, 200)

        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_update_class(self):
        self.client.force_login(self.admin)
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="????",
            subject="??",
            term="2026-?",
            created_by=self.admin,
        )

        response = self.client.post(
            reverse("core:class_detail", kwargs={"serial": classroom.serial}),
            {
                "name": "??????",
                "subject": "??",
                "term": "2027-?",
            },
        )

        self.assertEqual(response.status_code, 302)

        classroom.refresh_from_db()
        self.assertEqual(classroom.name, "??????")
        self.assertEqual(classroom.subject, "??")

    def test_reset_user_password(self):
        self.client.force_login(self.admin)
        user = User.objects.create_user(
            user_id="reset01",
            email="reset01@example.com",
            password="oldpass123",
            role=UserRole.STUDENT,
        )

        response = self.client.post(
            reverse("core:user_edit", kwargs={"pk": user.pk}),
            {
                "email": "reset01@example.com",
                "first_name": "??",
                "last_name": "??",
                "role": UserRole.STUDENT,
                "is_active": "on",
                "new_password1": "NewPass-2026!",
                "new_password2": "NewPass-2026!",
            },
        )

        self.assertEqual(response.status_code, 302)

        user.refresh_from_db()
        self.assertTrue(user.check_password("NewPass-2026!"))

    def test_admin_can_delete_user(self):
        target = User.objects.create_user(
            user_id="delete01",
            email="delete01@example.com",
            password="pass12345",
            role=UserRole.STUDENT,
        )
        target_pk = target.pk
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("core:user_delete", kwargs={"pk": target_pk}),
            {"confirm": "yes"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(User.objects.filter(pk=target_pk).exists())

    def test_admin_cannot_delete_self(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("core:user_delete", kwargs={"pk": self.admin.pk}),
            {"confirm": "yes"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())

    def test_admin_cannot_delete_user_with_created_classes(self):
        target = User.objects.create_user(
            user_id="delete02",
            email="delete02@example.com",
            password="pass12345",
            role=UserRole.TEACHER,
        )
        Classroom.objects.create(
            serial=uuid.uuid4(),
            name="?????",
            subject="??",
            term="2026-?",
            created_by=target,
        )
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("core:user_delete", kwargs={"pk": target.pk}),
            {"confirm": "yes"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(pk=target.pk).exists())

    def test_non_admin_cannot_delete_user(self):
        target = User.objects.create_user(
            user_id="delete03",
            email="delete03@example.com",
            password="pass12345",
            role=UserRole.STUDENT,
        )
        self.client.force_login(self.student)

        response = self.client.post(
            reverse("core:user_delete", kwargs={"pk": target.pk}),
            {"confirm": "yes"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("core:dashboard"))
        self.assertTrue(User.objects.filter(pk=target.pk).exists())

    def test_profile_page_accessible_to_student(self):
        self.client.force_login(self.student)

        response = self.client.get(reverse("core:profile"))

        self.assertEqual(response.status_code, 200)

    def test_update_own_profile(self):
        self.client.force_login(self.student)

        response = self.client.post(
            reverse("core:profile"),
            {
                "email": "student-new@example.com",
                "first_name": "新名字",
                "last_name": "同学",
                "new_password1": "NewPass-2026!",
                "new_password2": "NewPass-2026!",
            },
        )

        self.assertEqual(response.status_code, 302)

        self.student.refresh_from_db()
        self.assertEqual(self.student.first_name, "新名字")
        self.assertEqual(self.student.email, "student-new@example.com")
        self.assertTrue(self.student.check_password("NewPass-2026!"))
        self.assertEqual(self.student.role, UserRole.STUDENT)

    def test_user_has_uuid_serial(self):
        self.assertIsInstance(self.student.serial, uuid.UUID)

    def test_chinese_full_name(self):
        self.student.last_name = "张"
        self.student.first_name = "三"
        self.student.save(update_fields=["last_name", "first_name"])

        self.assertEqual(self.student.get_full_name(), "张三")

    def test_user_list_displays_full_uuid(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse("core:users"))

        self.assertContains(response, str(self.student.serial))

    def test_class_list_displays_full_uuid(self):
        self.client.force_login(self.admin)
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="UUID 展示班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )

        response = self.client.get(reverse("core:classes"))

        self.assertContains(response, str(classroom.serial))

    def test_runtime_setting_service_is_singleton(self):
        self.assertIs(RuntimeSettingService(), RuntimeSettingService())

    def test_runtime_setting_defaults(self):
        self.assertTrue(RuntimeSettingService().get("dify.enabled"))
        self.assertEqual(RuntimeSettingService().get("dify.chatflow.api_base"), "")

    def test_runtime_setting_set_and_get(self):
        RuntimeSettingService().set(
            "dify.chatflow.api_base",
            " https://dify.example.com/v1 ",
            actor=self.admin,
        )

        self.assertEqual(
            RuntimeSettingService().get("dify.chatflow.api_base"),
            "https://dify.example.com/v1",
        )
        row = RuntimeSetting.objects.get(pk="dify.chatflow.api_base")
        self.assertEqual(row.updated_by, self.admin)

    def test_settings_page_accessible_to_admin(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse("core:settings"))

        self.assertEqual(response.status_code, 200)

    def test_non_admin_cannot_open_settings(self):
        self.client.force_login(self.student)

        response = self.client.get(reverse("core:settings"))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("core:dashboard"))

    def test_update_settings(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("core:settings"),
            {
                "enabled": "on",
                "chatflow_api_base": "https://dify.example.com/v1",
                "chatflow_api_key": "secret-key",
                "welcome_text": "欢迎使用班级助手",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(RuntimeSettingService().get("dify.enabled"))
        self.assertEqual(
            RuntimeSettingService().get("dify.chatflow.api_base"),
            "https://dify.example.com/v1",
        )
        self.assertEqual(RuntimeSettingService().get("dify.chatflow.api_key"), "secret-key")
        self.assertEqual(
            RuntimeSettingService().get("assistant.welcome_text"),
            "欢迎使用班级助手",
        )

    def test_workflow_settings_save_and_blank_key_keeps_existing(self):
        self.client.force_login(self.admin)
        payload = {
            "enabled": "on",
            "chatflow_api_base": "",
            "chatflow_api_key": "",
            "workflow_assignment_generate_api_base": "https://workflow.example.com/v1",
            "workflow_assignment_generate_api_key": "workflow-secret",
            "welcome_text": "",
        }

        response = self.client.post(reverse("core:settings"), payload)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            RuntimeSettingService().get(
                "dify.workflow.assignment_generate.api_base"
            ),
            "https://workflow.example.com/v1",
        )
        self.assertEqual(
            RuntimeSettingService().get(
                "dify.workflow.assignment_generate.api_key"
            ),
            "workflow-secret",
        )

        payload["workflow_assignment_generate_api_key"] = ""
        payload["workflow_assignment_grade_api_base"] = "https://grade.example.com/v1"
        payload["workflow_assignment_grade_api_key"] = "grade-secret"
        response = self.client.post(reverse("core:settings"), payload)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            RuntimeSettingService().get(
                "dify.workflow.assignment_generate.api_key"
            ),
            "workflow-secret",
        )
        self.assertEqual(
            RuntimeSettingService().get(
                "dify.workflow.assignment_grade.api_base"
            ),
            "https://grade.example.com/v1",
        )
        self.assertEqual(
            RuntimeSettingService().get(
                "dify.workflow.assignment_grade.api_key"
            ),
            "grade-secret",
        )

        payload["workflow_assignment_grade_api_key"] = ""
        response = self.client.post(reverse("core:settings"), payload)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            RuntimeSettingService().get(
                "dify.workflow.assignment_grade.api_key"
            ),
            "grade-secret",
        )

    def test_ai_grade_submission_calls_workflow(self):
        import json
        from unittest.mock import patch

        from assistant.dify import DifyClient

        self.client.force_login(self.admin)
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="AI 批改班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        assignment = Assignment.objects.create(
            classroom=classroom,
            title="AI 批改作业",
            content="请说明解题步骤",
            created_by=self.admin,
            full_score="120.00",
        )
        submission = Submission.objects.create(
            assignment=assignment,
            student=self.student,
            answer="学生的作答内容",
        )
        url = reverse(
            "core:class_submission_ai_grade",
            kwargs={
                "serial": classroom.serial,
                "assignment_serial": assignment.serial,
                "submission_serial": submission.serial,
            },
        )
        captured = {}

        class FakeClient:
            def run_workflow(self, *, inputs, user):
                captured["inputs"] = inputs
                captured["user"] = user
                return {"score": "88.5", "feedback": "步骤清晰"}

        with patch.object(
            DifyClient,
            "for_workflow",
            return_value=FakeClient(),
        ) as for_workflow:
            response = self.client.post(
                url,
                data=json.dumps({"requirement": "重点检查解题步骤"}),
                content_type="application/json",
            )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["score"], "88.50")
        self.assertEqual(data["feedback"], "步骤清晰")
        self.assertIn("suggestion_id", data)
        self.assertIn("accept_url", data)
        suggestion = AISuggestionLog.objects.get(pk=data["suggestion_id"])
        self.assertEqual(
            suggestion.kind,
            AISuggestionLog.Kind.SUBMISSION_GRADE,
        )
        self.assertFalse(suggestion.accepted)
        for_workflow.assert_called_once_with("assignment_grade")
        self.assertEqual(captured["inputs"]["title"], "AI 批改作业")
        self.assertEqual(captured["inputs"]["content"], "请说明解题步骤")
        self.assertEqual(captured["inputs"]["subject"], "数学")
        self.assertEqual(captured["inputs"]["term"], "2026-秋")
        self.assertEqual(captured["inputs"]["class_name"], "AI 批改班")
        self.assertEqual(captured["inputs"]["question_type"], "简答题")
        self.assertEqual(captured["inputs"]["answer"], "学生的作答内容")
        self.assertEqual(captured["inputs"]["full_score"], "120.00")
        self.assertEqual(captured["inputs"]["requirement"], "重点检查解题步骤")
        self.assertTrue(captured["user"].startswith("ca-"))
        submission.refresh_from_db()
        self.assertIsNone(submission.score)
        self.assertEqual(submission.feedback, "")

        page = self.client.get(
            reverse(
                "core:class_submission_detail",
                kwargs={
                    "serial": classroom.serial,
                    "assignment_serial": assignment.serial,
                    "submission_serial": submission.serial,
                },
            )
        )
        self.assertContains(page, "AI 辅助批改")
        self.assertContains(page, "填入来自AI的批改")
        self.assertContains(
            page,
            reverse(
                "core:class_submission_ai_grade",
                kwargs={
                    "serial": classroom.serial,
                    "assignment_serial": assignment.serial,
                    "submission_serial": submission.serial,
                },
            ),
        )

    def test_ai_grade_submission_errors_and_permissions(self):
        import json
        from unittest.mock import patch

        from assistant.dify import DifyClient, DifyError

        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="AI 批改权限班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        assignment = Assignment.objects.create(
            classroom=classroom,
            title="AI 批改权限作业",
            created_by=self.admin,
        )
        submission = Submission.objects.create(
            assignment=assignment,
            student=self.student,
            answer="答案",
        )
        url = reverse(
            "core:class_submission_ai_grade",
            kwargs={
                "serial": classroom.serial,
                "assignment_serial": assignment.serial,
                "submission_serial": submission.serial,
            },
        )
        self.client.force_login(self.admin)

        class BadScoreClient:
            def run_workflow(self, *, inputs, user):
                return {"score": "abc", "feedback": ""}

        with patch.object(
            DifyClient,
            "for_workflow",
            return_value=BadScoreClient(),
        ):
            response = self.client.post(
                url,
                data=json.dumps({"requirement": ""}),
                content_type="application/json",
            )
        self.assertEqual(response.status_code, 502)
        self.assertIn("未返回有效的批改得分", response.json()["detail"])

        with patch.object(
            DifyClient,
            "for_workflow",
            side_effect=DifyError("not_configured", "not configured"),
        ):
            response = self.client.post(
                url,
                data=json.dumps({"requirement": ""}),
                content_type="application/json",
            )
        self.assertEqual(response.status_code, 503)
        self.assertIn("AI 批改工作流尚未配置", response.json()["detail"])

        self.client.force_login(self.student)
        response = self.client.post(
            url,
            data=json.dumps({"requirement": ""}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("core:dashboard"))

    def test_manual_grade_cannot_exceed_full_score(self):
        self.client.force_login(self.admin)
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="满分校验班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        assignment = Assignment.objects.create(
            classroom=classroom,
            title="满分校验作业",
            created_by=self.admin,
            full_score="10.00",
        )
        submission = Submission.objects.create(
            assignment=assignment,
            student=self.student,
            answer="答案",
        )
        url = reverse(
            "core:class_submission_detail",
            kwargs={
                "serial": classroom.serial,
                "assignment_serial": assignment.serial,
                "submission_serial": submission.serial,
            },
        )

        response = self.client.post(
            url,
            {"score": "11", "feedback": "超出满分"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "得分不能超过作业满分")
        self.assertContains(response, "作业满分：10.00")
        submission.refresh_from_db()
        self.assertIsNone(submission.score)
        self.assertIsNone(submission.graded_at)

    def test_ai_suggestion_accept_and_dashboard(self):
        AISuggestionLog.objects.create(
            user=self.admin,
            kind=AISuggestionLog.Kind.ASSIGNMENT_GENERATE,
            accepted=True,
        )
        AISuggestionLog.objects.create(
            user=self.admin,
            kind=AISuggestionLog.Kind.ASSIGNMENT_GENERATE,
            accepted=False,
        )
        pending = AISuggestionLog.objects.create(
            user=self.admin,
            kind=AISuggestionLog.Kind.SUBMISSION_GRADE,
            accepted=False,
        )
        self.client.force_login(self.admin)

        response = self.client.get(reverse("core:statistics"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "基础统计")
        self.assertContains(response, "AI 建议采纳率")
        self.assertContains(response, "33.3%")
        self.assertContains(response, "50.0%")
        self.assertContains(response, "0.0%")
        self.assertContains(response, "AI 出题")
        self.assertContains(response, "AI 批改")

        response = self.client.post(
            reverse(
                "core:ai_suggestion_accept",
                kwargs={"serial": pending.serial},
            )
        )
        self.assertEqual(response.status_code, 200)
        pending.refresh_from_db()
        self.assertTrue(pending.accepted)
        self.assertIsNotNone(pending.accepted_at)

        self.client.force_login(self.teacher)
        response = self.client.get(reverse("core:statistics"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("core:dashboard"))

        response = self.client.post(
            reverse(
                "core:ai_suggestion_accept",
                kwargs={"serial": pending.serial},
            )
        )
        self.assertEqual(response.status_code, 404)

        self.client.force_login(self.student)
        response = self.client.get(reverse("core:statistics"))
        self.assertEqual(response.status_code, 302)

    def test_email_service_configured_check(self):
        from core.services import EmailService

        RuntimeSettingService().set("email.enabled", True)
        RuntimeSettingService().set("email.host", "smtp.example.com")
        RuntimeSettingService().set("email.from_email", "noreply@example.com")
        self.assertTrue(EmailService.is_configured())

        RuntimeSettingService().set("email.enabled", False)
        self.assertFalse(EmailService.is_configured())

    def test_student_can_toggle_email_notifications_in_profile(self):
        self.student.email_notifications_enabled = False
        self.student.save(update_fields=["email_notifications_enabled"])
        self.client.force_login(self.student)
        payload = {
            "email": "student-mgmt@example.com",
            "last_name": "",
            "first_name": "",
            "new_password1": "",
            "new_password2": "",
            "email_notifications_enabled": "on",
        }

        response = self.client.post(reverse("core:profile"), payload)
        self.assertEqual(response.status_code, 302)
        self.student.refresh_from_db()
        self.assertTrue(self.student.email_notifications_enabled)

        payload.pop("email_notifications_enabled")
        response = self.client.post(reverse("core:profile"), payload)
        self.assertEqual(response.status_code, 302)
        self.student.refresh_from_db()
        self.assertFalse(self.student.email_notifications_enabled)

    def test_publishing_assignment_notifies_enabled_students(self):
        from unittest.mock import patch

        self.client.force_login(self.admin)
        self.student.email_notifications_enabled = True
        self.student.save(update_fields=["email_notifications_enabled"])
        disabled_student = User.objects.create_user(
            user_id="student-disabled-mail",
            email="student-disabled-mail@example.com",
            password="pass12345",
            role=UserRole.STUDENT,
            email_notifications_enabled=False,
        )
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="邮件通知班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        Enrollment.objects.create(classroom=classroom, student=self.student)
        Enrollment.objects.create(classroom=classroom, student=disabled_student)

        with (
            patch(
                "core.notifications.EmailService.is_configured",
                return_value=True,
            ),
            patch(
                "core.notifications.EmailService.send_html"
            ) as send_html,
        ):
            response = self.client.post(
                reverse(
                    "core:class_assignment_create",
                    kwargs={"serial": classroom.serial},
                ),
                {
                    "title": "邮件通知作业",
                    "content": "题目",
                    "question_type": Assignment.QuestionType.SHORT_ANSWER,
                    "full_score": "100",
                },
            )

        self.assertEqual(response.status_code, 302)
        send_html.assert_called_once()
        kwargs = send_html.call_args.kwargs
        self.assertEqual(kwargs["to_email"], self.student.email)
        self.assertIn("邮件通知作业", kwargs["subject"])
        self.assertIn("新作业已布置", kwargs["heading"])
        self.assertIn("邮件通知班", kwargs["content"])
        self.assertIn("邮件通知作业", kwargs["content"])
        self.assertTrue(kwargs["action_url"].startswith("http://testserver"))
        self.assertIn(str(classroom.serial), kwargs["action_url"])

    def test_publishing_assignment_skips_when_email_not_configured(self):
        from unittest.mock import patch

        self.client.force_login(self.admin)
        self.student.email_notifications_enabled = True
        self.student.save(update_fields=["email_notifications_enabled"])
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="未配置邮件班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        Enrollment.objects.create(classroom=classroom, student=self.student)

        with (
            patch(
                "core.notifications.EmailService.is_configured",
                return_value=False,
            ),
            patch(
                "core.notifications.EmailService.send_html"
            ) as send_html,
        ):
            response = self.client.post(
                reverse(
                    "core:class_assignment_create",
                    kwargs={"serial": classroom.serial},
                ),
                {
                    "title": "不发送邮件作业",
                    "content": "题目",
                    "question_type": Assignment.QuestionType.SHORT_ANSWER,
                    "full_score": "100",
                },
            )

        self.assertEqual(response.status_code, 302)
        send_html.assert_not_called()

    def test_site_base_url_is_used_for_notification_links(self):
        from django.test import RequestFactory

        from core.notifications import AssignmentNotificationService

        path = reverse(
            "core:class_assignment_detail",
            kwargs={
                "serial": uuid.uuid4(),
                "assignment_serial": uuid.uuid4(),
            },
        )
        request = RequestFactory().get("/")

        RuntimeSettingService().set("site.base_url", "")
        self.assertEqual(
            AssignmentNotificationService.build_action_url(request, path),
            f"http://testserver{path}",
        )

        RuntimeSettingService().set(
            "site.base_url",
            "https://classagent.example.com/",
        )
        self.assertEqual(
            AssignmentNotificationService.build_action_url(request, path),
            f"https://classagent.example.com{path}",
        )

    def test_site_base_url_setting_saved_and_validated(self):
        self.client.force_login(self.admin)
        payload = {
            "enabled": "on",
            "chatflow_api_base": "",
            "chatflow_api_key": "",
            "welcome_text": "",
            "site_base_url": " https://classagent.example.com/ ",
        }

        response = self.client.post(reverse("core:settings"), payload)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            RuntimeSettingService().get("site.base_url"),
            "https://classagent.example.com",
        )

        response = self.client.post(
            reverse("core:settings"),
            {
                **payload,
                "site_base_url": "classagent.example.com",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "部署地址必须以 http:// 或 https:// 开头。",
        )

    def test_grading_and_returning_notify_student(self):
        from unittest.mock import patch

        self.client.force_login(self.admin)
        self.student.email_notifications_enabled = True
        self.student.save(update_fields=["email_notifications_enabled"])
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="批改通知班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        assignment = Assignment.objects.create(
            classroom=classroom,
            title="批改通知作业",
            created_by=self.admin,
        )
        submission = Submission.objects.create(
            assignment=assignment,
            student=self.student,
            answer="学生答案",
        )
        url = reverse(
            "core:class_submission_detail",
            kwargs={
                "serial": classroom.serial,
                "assignment_serial": assignment.serial,
                "submission_serial": submission.serial,
            },
        )

        with (
            patch(
                "core.notifications.EmailService.is_configured",
                return_value=True,
            ),
            patch(
                "core.notifications.EmailService.send_html"
            ) as send_html,
        ):
            response = self.client.post(
                url,
                {"score": "92.5", "feedback": "步骤清晰"},
            )
        self.assertEqual(response.status_code, 302)
        send_html.assert_called_once()
        kwargs = send_html.call_args.kwargs
        self.assertEqual(kwargs["to_email"], self.student.email)
        self.assertIn("作业已批改", kwargs["subject"])
        self.assertIn("92.50", kwargs["content"])
        self.assertIn("步骤清晰", kwargs["content"])

        with (
            patch(
                "core.notifications.EmailService.is_configured",
                return_value=True,
            ),
            patch(
                "core.notifications.EmailService.send_html"
            ) as send_html,
        ):
            response = self.client.post(
                url,
                {
                    "action": "return_submission",
                    "reason": "请补充步骤",
                },
            )
        self.assertEqual(response.status_code, 302)
        send_html.assert_called_once()
        kwargs = send_html.call_args.kwargs
        self.assertEqual(kwargs["to_email"], self.student.email)
        self.assertIn("作业被打回", kwargs["subject"])
        self.assertIn("请补充步骤", kwargs["content"])

    def test_grading_does_not_notify_disabled_student(self):
        from unittest.mock import patch

        self.client.force_login(self.admin)
        self.student.email_notifications_enabled = False
        self.student.save(update_fields=["email_notifications_enabled"])
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="不通知班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        assignment = Assignment.objects.create(
            classroom=classroom,
            title="不通知作业",
            created_by=self.admin,
        )
        submission = Submission.objects.create(
            assignment=assignment,
            student=self.student,
            answer="答案",
        )

        with (
            patch(
                "core.notifications.EmailService.is_configured",
                return_value=True,
            ),
            patch(
                "core.notifications.EmailService.send_html"
            ) as send_html,
        ):
            response = self.client.post(
                reverse(
                    "core:class_submission_detail",
                    kwargs={
                        "serial": classroom.serial,
                        "assignment_serial": assignment.serial,
                        "submission_serial": submission.serial,
                    },
                ),
                {"score": "90", "feedback": ""},
            )

        self.assertEqual(response.status_code, 302)
        send_html.assert_not_called()

    def test_ai_generate_assignment_calls_workflow(self):
        import json
        from unittest.mock import patch

        from assistant.dify import DifyClient

        self.client.force_login(self.admin)
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="AI 出题班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        captured = {}

        class FakeClient:
            def run_workflow(self, *, inputs, user):
                captured["inputs"] = inputs
                captured["user"] = user
                return {"content": "AI 题目内容"}

        with patch.object(
            DifyClient,
            "for_workflow",
            return_value=FakeClient(),
        ) as for_workflow:
            response = self.client.post(
                reverse(
                    "core:class_assignment_ai_generate",
                    kwargs={"serial": classroom.serial},
                ),
                data=json.dumps(
                    {"title": "当前作业标题", "requirement": "出一道基础题"}
                ),
                content_type="application/json",
            )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["content"], "AI 题目内容")
        self.assertIn("suggestion_id", data)
        self.assertIn("accept_url", data)
        suggestion = AISuggestionLog.objects.get(pk=data["suggestion_id"])
        self.assertEqual(
            suggestion.kind,
            AISuggestionLog.Kind.ASSIGNMENT_GENERATE,
        )
        self.assertFalse(suggestion.accepted)
        for_workflow.assert_called_once_with("assignment_generate")
        self.assertEqual(captured["inputs"]["title"], "当前作业标题")
        self.assertEqual(captured["inputs"]["subject"], "数学")
        self.assertEqual(captured["inputs"]["term"], "2026-秋")
        self.assertEqual(captured["inputs"]["class_name"], "AI 出题班")
        self.assertEqual(captured["inputs"]["question_type"], "简答题")
        self.assertEqual(captured["inputs"]["requirement"], "出一道基础题")
        self.assertTrue(captured["user"].startswith("ca-"))
        self.assertFalse(Assignment.objects.filter(classroom=classroom).exists())

    def test_ai_generate_assignment_validates_requirement(self):
        self.client.force_login(self.admin)
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="AI 校验班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        url = reverse(
            "core:class_assignment_ai_generate",
            kwargs={"serial": classroom.serial},
        )

        response = self.client.post(
            url,
            data='{"requirement": ""}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"], "请填写出题要求。")

        response = self.client.post(
            url,
            data="not-json",
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_ai_generate_assignment_reports_workflow_not_configured(self):
        import json
        from unittest.mock import patch

        from assistant.dify import DifyClient, DifyError

        self.client.force_login(self.admin)
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="AI 未配置班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        url = reverse(
            "core:class_assignment_ai_generate",
            kwargs={"serial": classroom.serial},
        )

        with patch.object(
            DifyClient,
            "for_workflow",
            side_effect=DifyError("not_configured", "not configured"),
        ):
            response = self.client.post(
                url,
                data=json.dumps({"requirement": "出题"}),
                content_type="application/json",
            )

        self.assertEqual(response.status_code, 503)
        self.assertIn("AI 出题工作流尚未配置", response.json()["detail"])

        self.client.force_login(self.student)
        response = self.client.post(
            url,
            data=json.dumps({"requirement": "出题"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("core:dashboard"))

    def test_email_settings_save_and_blank_password_keeps_existing(self):
        self.client.force_login(self.admin)
        payload = {
            "enabled": "on",
            "chatflow_api_base": "",
            "chatflow_api_key": "",
            "welcome_text": "",
            "email_enabled": "on",
            "email_host": "smtp.example.com",
            "email_port": "465",
            "email_username": "mailer@example.com",
            "email_password": "mail-secret",
            "email_use_tls": "on",
            "email_from_email": "noreply@example.com",
        }

        response = self.client.post(reverse("core:settings"), payload)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(RuntimeSettingService().get("email.enabled"))
        self.assertEqual(RuntimeSettingService().get("email.host"), "smtp.example.com")
        self.assertEqual(RuntimeSettingService().get("email.port"), "465")
        self.assertEqual(RuntimeSettingService().get("email.password"), "mail-secret")

        payload["email_password"] = ""
        payload["email_port"] = ""
        response = self.client.post(reverse("core:settings"), payload)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(RuntimeSettingService().get("email.password"), "mail-secret")
        self.assertEqual(RuntimeSettingService().get("email.port"), "587")

    def test_invalid_email_port_is_rejected(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("core:settings"),
            {
                "enabled": "on",
                "chatflow_api_base": "",
                "chatflow_api_key": "",
                "welcome_text": "",
                "email_enabled": "on",
                "email_host": "smtp.example.com",
                "email_port": "abc",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "端口必须是 1 到 65535 之间的数字。")

    def test_email_service_sends_html_test_message(self):
        from unittest.mock import patch

        from core.services import EmailService, RuntimeSettingService

        RuntimeSettingService().set("email.host", "smtp.example.com")
        RuntimeSettingService().set("email.port", "587")
        RuntimeSettingService().set("email.from_email", "noreply@example.com")

        sent = []

        class FakeConnection:
            def send_messages(self, messages):
                sent.extend(messages)
                return len(messages)

        with patch.object(
            EmailService,
            "_connection",
            return_value=(FakeConnection(), "noreply@example.com"),
        ):
            EmailService.send_test("tester@example.com")

        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0].to, ["tester@example.com"])
        self.assertEqual(sent[0].from_email, "noreply@example.com")
        self.assertEqual(sent[0].subject, "ClassAgent 测试邮件")
        html = sent[0].alternatives[0][0]
        self.assertIn("邮箱服务器测试", html)

    def test_send_test_email(self):
        from unittest.mock import patch

        self.client.force_login(self.admin)

        with patch("core.views.settings.EmailService.send_test") as send_test:
            response = self.client.post(
                reverse("core:settings"),
                {
                    "action": "send_test_email",
                    "to_email": "tester@example.com",
                },
            )

        self.assertEqual(response.status_code, 302)
        send_test.assert_called_once_with("tester@example.com")

    def test_send_test_email_reports_failure(self):
        from unittest.mock import patch

        from core.services import EmailNotConfigured

        self.client.force_login(self.admin)

        with patch(
            "core.views.settings.EmailService.send_test",
            side_effect=EmailNotConfigured("请先配置并保存 SMTP 服务器。"),
        ):
            response = self.client.post(
                reverse("core:settings"),
                {
                    "action": "send_test_email",
                    "to_email": "tester@example.com",
                },
                follow=True,
            )

        self.assertContains(response, "测试邮件发送失败")

    def test_send_test_email_rejects_invalid_address(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("core:settings"),
            {
                "action": "send_test_email",
                "to_email": "not-an-email",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "请输入有效的邮箱地址。")

    def test_settings_export_and_import(self):
        import io
        import json

        self.client.force_login(self.admin)
        RuntimeSettingService().set("dify.chatflow.api_base", "https://dify.example.com/v1")
        RuntimeSettingService().set("assistant.welcome_text", "欢迎")

        response = self.client.get(reverse("core:settings_export"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        payload = json.loads(response.content.decode("utf-8"))
        self.assertEqual(payload["settings"]["dify.chatflow.api_base"], "https://dify.example.com/v1")
        self.assertEqual(payload["settings"]["assistant.welcome_text"], "欢迎")

        import_payload = json.dumps(
            {
                "version": 1,
                "settings": {
                    "dify.chatflow.api_base": "https://new.example.com/v1",
                    "email.enabled": True,
                    "unknown.key": "ignored",
                },
            }
        ).encode("utf-8")
        upload = io.BytesIO(import_payload)
        upload.name = "settings.json"

        response = self.client.post(
            reverse("core:settings_import"),
            {"file": upload},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            RuntimeSettingService().get("dify.chatflow.api_base"),
            "https://new.example.com/v1",
        )
        self.assertTrue(RuntimeSettingService().get("email.enabled"))

    def test_settings_import_rejects_invalid_file(self):
        import io

        self.client.force_login(self.admin)
        upload = io.BytesIO(b"not json")
        upload.name = "bad.json"

        response = self.client.post(
            reverse("core:settings_import"),
            {"file": upload},
            follow=True,
        )

        self.assertContains(response, "配置文件不是有效的 JSON")

    def test_non_admin_cannot_import_or_export_settings(self):
        self.client.force_login(self.student)

        for name in ("core:settings_export", "core:settings_import"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302)
            self.assertEqual(response.url, reverse("core:dashboard"))

    def test_blank_api_key_keeps_existing(self):
        RuntimeSettingService().set("dify.chatflow.api_key", "existing-key", actor=self.admin)
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("core:settings"),
            {
                "enabled": "on",
                "chatflow_api_base": "",
                "chatflow_api_key": "",
                "welcome_text": "",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(RuntimeSettingService().get("dify.chatflow.api_key"), "existing-key")

    def test_teacher_can_manage_taught_class(self):
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="教师管理班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        Teaching.objects.create(classroom=classroom, teacher=self.teacher)
        self.client.force_login(self.teacher)

        response = self.client.get(reverse("core:classes"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "教师管理班")

        for name in (
            "core:class_detail",
            "core:class_members",
            "core:class_assignments",
            "core:class_assignment_create",
        ):
            response = self.client.get(
                reverse(name, kwargs={"serial": classroom.serial})
            )
            self.assertEqual(response.status_code, 200, name)

    def test_teacher_cannot_manage_other_class(self):
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="管理员班级",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        self.client.force_login(self.teacher)

        for name in (
            "core:class_detail",
            "core:class_members",
            "core:class_assignments",
            "core:class_assignment_create",
        ):
            response = self.client.get(
                reverse(name, kwargs={"serial": classroom.serial})
            )
            self.assertEqual(response.status_code, 404, name)

    def test_teacher_cannot_open_admin_pages(self):
        self.client.force_login(self.teacher)

        for name in ("core:users", "core:settings", "core:class_create"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertEqual(response.url, reverse("core:dashboard"))

    def test_class_management_sidebar(self):
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="侧边栏班级",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        Teaching.objects.create(classroom=classroom, teacher=self.teacher)
        self.client.force_login(self.teacher)

        response = self.client.get(
            reverse("core:class_detail", kwargs={"serial": classroom.serial})
        )

        self.assertContains(response, "返回上级")
        self.assertContains(
            response,
            f'href="{reverse("core:classes")}"',
        )
        self.assertContains(response, "班级基本信息")
        self.assertContains(response, "班级成员")
        self.assertContains(response, "作业列表")

    def test_assignment_form_back_returns_to_assignment_list(self):
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="作业返回班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse(
                "core:class_assignment_create",
                kwargs={"serial": classroom.serial},
            )
        )

        self.assertContains(
            response,
            f'href="{reverse("core:class_assignments", kwargs={"serial": classroom.serial})}"',
        )

    def test_assignment_page_lists_and_creates_assignments(self):
        self.client.force_login(self.admin)
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="作业入口班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        Assignment.objects.create(
            classroom=classroom,
            title="已有作业",
            content="旧题目",
            created_by=self.admin,
        )
        url = reverse("core:class_assignments", kwargs={"serial": classroom.serial})
        create_url = reverse(
            "core:class_assignment_create",
            kwargs={"serial": classroom.serial},
        )

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "已有作业")
        self.assertContains(response, "简答题")
        self.assertContains(response, "布置作业")

        response = self.client.get(create_url)
        self.assertEqual(response.status_code, 200)

        response = self.client.post(
            create_url,
            {
                "title": "新作业",
                "content": "请写出 1 + 1 的结果。",
                "question_type": Assignment.QuestionType.SHORT_ANSWER,
                "full_score": "100",
            },
        )
        self.assertEqual(response.status_code, 302)
        assignment = Assignment.objects.get(title="新作业")
        self.assertEqual(assignment.classroom, classroom)
        self.assertEqual(assignment.created_by, self.admin)
        self.assertEqual(assignment.question_type, Assignment.QuestionType.SHORT_ANSWER)

    def test_assignment_detail_filters_and_search(self):
        from django.utils import timezone

        self.client.force_login(self.admin)
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="作业查看班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        assignment = Assignment.objects.create(
            classroom=classroom,
            title="查看测试作业",
            content="题目",
            created_by=self.admin,
        )
        student2 = User.objects.create_user(
            user_id="student-name",
            email="student-name@example.com",
            password="pass12345",
            role=UserRole.STUDENT,
            last_name="欧阳",
            first_name="明",
        )
        graded = Submission.objects.create(
            assignment=assignment,
            student=self.student,
            answer="已批改答案",
            score="90.00",
            feedback="不错",
            graded_by=self.admin,
            graded_at=timezone.now(),
        )
        Submission.objects.create(
            assignment=assignment,
            student=student2,
            answer="未批改答案",
        )
        url = reverse(
            "core:class_assignment_detail",
            kwargs={
                "serial": classroom.serial,
                "assignment_serial": assignment.serial,
            },
        )

        submission_url = reverse(
            "core:class_submission_detail",
            kwargs={
                "serial": classroom.serial,
                "assignment_serial": assignment.serial,
                "submission_serial": graded.serial,
            },
        )

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "平均分 90.00")
        self.assertContains(response, "student-mgmt")
        self.assertContains(response, "欧阳明")
        self.assertNotContains(response, "已批改答案")
        self.assertNotContains(response, "未批改答案")
        self.assertContains(response, f'href="{submission_url}"')
        self.assertContains(response, "全部 2")
        self.assertContains(response, "已批改 1")
        self.assertContains(response, "未批改 1")

        response = self.client.get(url, {"status": "graded"})
        self.assertContains(response, "student-mgmt")
        self.assertNotContains(response, "欧阳明")

        response = self.client.get(url, {"status": "pending"})
        self.assertContains(response, "欧阳明")
        self.assertNotContains(response, "student-mgmt")

        response = self.client.get(url, {"q": "欧阳明"})
        self.assertContains(response, "欧阳明")
        self.assertNotContains(response, "student-mgmt")

        response = self.client.get(url, {"q": "student-mgmt"})
        self.assertContains(response, "student-mgmt")
        self.assertNotContains(response, "欧阳明")

        response = self.client.get(submission_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "已批改答案")
        self.assertContains(response, "不错")
        self.assertContains(response, "返回上级")
        self.assertContains(response, f'href="{url}"')

        response = self.client.post(
            submission_url,
            {
                "score": "88.5",
                "feedback": "继续保持",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, url)
        graded.refresh_from_db()
        self.assertEqual(str(graded.score), "88.50")
        self.assertEqual(graded.feedback, "继续保持")
        self.assertEqual(graded.graded_by, self.admin)
        self.assertIsNotNone(graded.graded_at)

    def test_assignment_allow_edit_after_submit_config(self):
        self.client.force_login(self.admin)
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="修改配置班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        assignment = Assignment.objects.create(
            classroom=classroom,
            title="修改配置作业",
            created_by=self.admin,
        )
        self.assertTrue(assignment.allow_edit_after_submit)
        url = reverse(
            "core:class_assignment_edit",
            kwargs={
                "serial": classroom.serial,
                "assignment_serial": assignment.serial,
            },
        )

        response = self.client.post(
            url,
            {
                "title": "修改配置作业",
                "content": "题目",
                "question_type": Assignment.QuestionType.SHORT_ANSWER,
                "full_score": "100",
            },
        )

        self.assertEqual(response.status_code, 302)
        assignment.refresh_from_db()
        self.assertFalse(assignment.allow_edit_after_submit)

    def test_student_cannot_edit_answer_when_disallowed(self):
        self.client.force_login(self.student)
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="禁止修改班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        Enrollment.objects.create(classroom=classroom, student=self.student)
        assignment = Assignment.objects.create(
            classroom=classroom,
            title="禁止修改作业",
            created_by=self.admin,
            allow_edit_after_submit=False,
        )
        url = reverse(
            "core:class_assignment_detail",
            kwargs={
                "serial": classroom.serial,
                "assignment_serial": assignment.serial,
            },
        )

        response = self.client.post(url, {"answer": "第一次答案"})
        self.assertEqual(response.status_code, 302)
        submission = Submission.objects.get(
            assignment=assignment,
            student=self.student,
        )
        self.assertEqual(submission.answer, "第一次答案")

        response = self.client.post(url, {"answer": "试图修改"})
        self.assertEqual(response.status_code, 302)
        submission.refresh_from_db()
        self.assertEqual(submission.answer, "第一次答案")

        page = self.client.get(url)
        self.assertContains(page, "不允许提交后修改")

    def test_teacher_can_return_submission_and_student_can_resubmit(self):
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="打回测试班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        Teaching.objects.create(classroom=classroom, teacher=self.teacher)
        Enrollment.objects.create(classroom=classroom, student=self.student)
        assignment = Assignment.objects.create(
            classroom=classroom,
            title="打回测试作业",
            created_by=self.admin,
            allow_edit_after_submit=False,
        )
        submission = Submission.objects.create(
            assignment=assignment,
            student=self.student,
            answer="旧答案",
            score="80.00",
            feedback="旧评语",
            graded_by=self.teacher,
            graded_at=timezone.now(),
        )
        submission_url = reverse(
            "core:class_submission_detail",
            kwargs={
                "serial": classroom.serial,
                "assignment_serial": assignment.serial,
                "submission_serial": submission.serial,
            },
        )
        list_url = reverse(
            "core:class_assignment_detail",
            kwargs={
                "serial": classroom.serial,
                "assignment_serial": assignment.serial,
            },
        )
        self.client.force_login(self.teacher)

        response = self.client.post(
            submission_url,
            {
                "action": "return_submission",
                "reason": "请补充解题过程",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, list_url)
        submission.refresh_from_db()
        self.assertIsNotNone(submission.returned_at)
        self.assertEqual(submission.returned_by, self.teacher)
        self.assertEqual(submission.return_reason, "请补充解题过程")
        self.assertIsNone(submission.score)
        self.assertEqual(submission.feedback, "")
        self.assertIsNone(submission.graded_at)

        response = self.client.get(list_url)
        self.assertContains(response, "已打回")

        self.client.force_login(self.student)
        student_url = reverse(
            "core:class_assignment_detail",
            kwargs={
                "serial": classroom.serial,
                "assignment_serial": assignment.serial,
            },
        )
        page = self.client.get(student_url)
        self.assertContains(page, "请补充解题过程")
        self.assertContains(page, "重新提交答案")

        response = self.client.post(student_url, {"answer": "新答案"})
        self.assertEqual(response.status_code, 302)
        submission.refresh_from_db()
        self.assertEqual(submission.answer, "新答案")
        self.assertIsNone(submission.returned_at)
        self.assertIsNone(submission.returned_by)
        self.assertEqual(submission.return_reason, "")

    def test_assignment_lists_show_average_score(self):
        self.client.force_login(self.admin)
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="平均分测试班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        assignment = Assignment.objects.create(
            classroom=classroom,
            title="平均分作业",
            created_by=self.admin,
        )
        Submission.objects.create(
            assignment=assignment,
            student=self.student,
            answer="答案一",
            score="80.00",
        )
        student2 = User.objects.create_user(
            user_id="student-average",
            email="student-average@example.com",
            password="pass12345",
            role=UserRole.STUDENT,
        )
        Submission.objects.create(
            assignment=assignment,
            student=student2,
            answer="答案二",
            score="100.00",
        )
        empty_assignment = Assignment.objects.create(
            classroom=classroom,
            title="暂无成绩作业",
            created_by=self.admin,
        )

        response = self.client.get(
            reverse("core:class_assignments", kwargs={"serial": classroom.serial})
        )
        self.assertContains(response, "平均分 90.00")
        self.assertContains(response, "平均分 --")

        response = self.client.get(reverse("core:assignments"))
        self.assertContains(response, "平均分 90.00")
        self.assertContains(response, "平均分 --")
        self.assertIsNotNone(empty_assignment.serial)

    def test_assignment_can_be_edited(self):
        self.client.force_login(self.admin)
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="作业编辑班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        assignment = Assignment.objects.create(
            classroom=classroom,
            title="旧标题",
            content="旧内容",
            created_by=self.admin,
        )
        url = reverse(
            "core:class_assignment_edit",
            kwargs={
                "serial": classroom.serial,
                "assignment_serial": assignment.serial,
            },
        )

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "编辑作业")
        self.assertContains(response, "旧标题")

        self.assertEqual(str(assignment.full_score), "100.00")

        response = self.client.post(
            url,
            {
                "title": "新标题",
                "content": "新内容",
                "question_type": Assignment.QuestionType.SHORT_ANSWER,
                "full_score": "120.5",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            reverse(
                "core:class_assignment_detail",
                kwargs={
                    "serial": classroom.serial,
                    "assignment_serial": assignment.serial,
                },
            ),
        )
        assignment.refresh_from_db()
        self.assertEqual(assignment.title, "新标题")
        self.assertEqual(assignment.content, "新内容")
        self.assertEqual(str(assignment.full_score), "120.50")
        self.assertEqual(assignment.classroom, classroom)
        self.assertEqual(assignment.created_by, self.admin)

    def test_assignment_can_be_deleted_with_confirmation(self):
        self.client.force_login(self.admin)
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="作业删除班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        assignment = Assignment.objects.create(
            classroom=classroom,
            title="待删除作业",
            created_by=self.admin,
        )
        Submission.objects.create(
            assignment=assignment,
            student=self.student,
            answer="答案",
        )
        url = reverse(
            "core:class_assignment_delete",
            kwargs={
                "serial": classroom.serial,
                "assignment_serial": assignment.serial,
            },
        )

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "待删除作业")
        self.assertContains(response, "1 份")
        self.assertTrue(Assignment.objects.filter(pk=assignment.pk).exists())

        response = self.client.post(url, {})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, url)
        self.assertTrue(Assignment.objects.filter(pk=assignment.pk).exists())

        response = self.client.post(url, {"confirm": "yes"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            reverse(
                "core:class_assignments",
                kwargs={"serial": classroom.serial},
            ),
        )
        self.assertFalse(Assignment.objects.filter(pk=assignment.pk).exists())
        self.assertFalse(Submission.objects.filter(assignment_id=assignment.pk).exists())

    def test_teacher_cannot_delete_other_class_assignment(self):
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="管理员删除班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        assignment = Assignment.objects.create(
            classroom=classroom,
            title="管理员作业",
            created_by=self.admin,
        )
        self.client.force_login(self.teacher)

        response = self.client.get(
            reverse(
                "core:class_assignment_delete",
                kwargs={
                    "serial": classroom.serial,
                    "assignment_serial": assignment.serial,
                },
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_teacher_can_edit_taught_class_assignment_only(self):
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="教师编辑班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        Teaching.objects.create(classroom=classroom, teacher=self.teacher)
        assignment = Assignment.objects.create(
            classroom=classroom,
            title="教师编辑作业",
            created_by=self.admin,
        )
        other_assignment = Assignment.objects.create(
            classroom=classroom,
            title="其他班作业",
            created_by=self.admin,
        )
        self.client.force_login(self.teacher)

        response = self.client.get(
            reverse(
                "core:class_assignment_edit",
                kwargs={
                    "serial": classroom.serial,
                    "assignment_serial": assignment.serial,
                },
            )
        )
        self.assertEqual(response.status_code, 200)

        response = self.client.get(
            reverse(
                "core:class_assignment_edit",
                kwargs={
                    "serial": classroom.serial,
                    "assignment_serial": uuid.uuid4(),
                },
            )
        )
        self.assertEqual(response.status_code, 404)
        self.assertIsNotNone(other_assignment.serial)

    def test_teacher_can_view_assignment_submissions(self):
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="教师查看班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        Teaching.objects.create(classroom=classroom, teacher=self.teacher)
        assignment = Assignment.objects.create(
            classroom=classroom,
            title="教师查看作业",
            created_by=self.admin,
        )
        self.client.force_login(self.teacher)

        response = self.client.get(
            reverse(
                "core:class_assignment_detail",
                kwargs={
                    "serial": classroom.serial,
                    "assignment_serial": assignment.serial,
                },
            )
        )

        self.assertEqual(response.status_code, 200)

    def test_student_pages_show_only_enrolled_classes_and_assignments(self):
        self.client.force_login(self.student)
        mine = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="学生已选班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        other = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="学生未选班",
            subject="物理",
            term="2026-秋",
            created_by=self.admin,
        )
        Enrollment.objects.create(classroom=mine, student=self.student)
        assignment = Assignment.objects.create(
            classroom=mine,
            title="学生作业",
            content="题目",
            created_by=self.admin,
        )
        Assignment.objects.create(
            classroom=other,
            title="其他班作业",
            created_by=self.admin,
        )

        response = self.client.get(reverse("core:classes"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "学生已选班")
        self.assertNotContains(response, "学生未选班")
        self.assertContains(response, "进入班级")

        response = self.client.get(
            reverse(
                "core:class_detail",
                kwargs={"serial": mine.serial},
            )
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "班级基本信息")
        self.assertContains(response, "返回上级")
        self.assertContains(response, f'href="{reverse("core:classes")}"')
        self.assertNotContains(response, "其他班作业")

        response = self.client.get(
            reverse(
                "core:class_detail",
                kwargs={"serial": other.serial},
            )
        )
        self.assertEqual(response.status_code, 404)

        response = self.client.get(
            reverse(
                "core:class_assignments",
                kwargs={"serial": mine.serial},
            )
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "学生作业")
        self.assertNotContains(response, "其他班作业")
        self.assertContains(response, "未提交")
        self.assertContains(response, "返回上级")
        self.assertContains(
            response,
            f'href="{reverse("core:class_detail", kwargs={"serial": mine.serial})}"',
        )

        response = self.client.get(reverse("core:assignments"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "学生作业")
        self.assertContains(response, "返回工作台")

        response = self.client.get(
            reverse(
                "core:class_assignment_detail",
                kwargs={
                    "serial": mine.serial,
                    "assignment_serial": assignment.serial,
                },
            )
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "完成作业")
        self.assertContains(response, "返回上级")
        self.assertContains(
            response,
            f'href="{reverse("core:class_assignments", kwargs={"serial": mine.serial})}"',
        )

    def test_student_can_submit_and_update_answer_until_graded(self):
        from django.utils import timezone

        self.client.force_login(self.student)
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="学生答题班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        Enrollment.objects.create(classroom=classroom, student=self.student)
        assignment = Assignment.objects.create(
            classroom=classroom,
            title="答题作业",
            created_by=self.admin,
        )
        url = reverse(
            "core:class_assignment_detail",
            kwargs={
                "serial": classroom.serial,
                "assignment_serial": assignment.serial,
            },
        )

        response = self.client.post(url, {"answer": "第一次答案"})
        self.assertEqual(response.status_code, 302)
        submission = Submission.objects.get(
            assignment=assignment,
            student=self.student,
        )
        self.assertEqual(submission.answer, "第一次答案")
        self.assertIsNone(submission.graded_at)

        response = self.client.post(url, {"answer": "更新后的答案"})
        self.assertEqual(response.status_code, 302)
        submission.refresh_from_db()
        self.assertEqual(submission.answer, "更新后的答案")

        submission.score = "95.00"
        submission.feedback = "很好"
        submission.graded_by = self.admin
        submission.graded_at = timezone.now()
        submission.save()

        response = self.client.post(url, {"answer": "试图修改"})
        self.assertEqual(response.status_code, 302)
        submission.refresh_from_db()
        self.assertEqual(submission.answer, "更新后的答案")
        self.assertEqual(str(submission.score), "95.00")

        page = self.client.get(url)
        self.assertContains(page, "95.00")
        self.assertContains(page, "很好")
        self.assertContains(page, "答案不可再修改")

    def test_student_cannot_open_staff_only_class_pages(self):
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="学生权限班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        self.client.force_login(self.student)

        for url in (
            reverse("core:class_members", kwargs={"serial": classroom.serial}),
            reverse(
                "core:class_assignment_create",
                kwargs={"serial": classroom.serial},
            ),
            reverse("core:class_create"),
        ):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertEqual(response.url, reverse("core:dashboard"))

    def test_unified_pages_render_by_role(self):
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="统一路由班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        Enrollment.objects.create(classroom=classroom, student=self.student)
        assignment = Assignment.objects.create(
            classroom=classroom,
            title="统一路由作业",
            created_by=self.admin,
        )

        self.client.force_login(self.admin)
        response = self.client.get(reverse("core:classes"))
        self.assertContains(response, "全部教学班")
        response = self.client.get(
            reverse("core:class_detail", kwargs={"serial": classroom.serial})
        )
        self.assertContains(response, "班级名称")
        response = self.client.get(reverse("core:assignments"))
        self.assertContains(response, "全部作业")
        response = self.client.get(
            reverse(
                "core:class_assignment_detail",
                kwargs={
                    "serial": classroom.serial,
                    "assignment_serial": assignment.serial,
                },
            )
        )
        self.assertContains(response, "学生提交")

        self.client.force_login(self.student)
        response = self.client.get(reverse("core:classes"))
        self.assertContains(response, "进入班级")
        response = self.client.get(
            reverse("core:class_detail", kwargs={"serial": classroom.serial})
        )
        self.assertContains(response, "班级基本信息")
        response = self.client.get(reverse("core:assignments"))
        self.assertContains(response, "我的作业")
        response = self.client.get(
            reverse(
                "core:class_assignment_detail",
                kwargs={
                    "serial": classroom.serial,
                    "assignment_serial": assignment.serial,
                },
            )
        )
        self.assertContains(response, "完成作业")

    def test_teacher_can_create_assignment_for_taught_class(self):
        classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="教师作业班",
            subject="数学",
            term="2026-秋",
            created_by=self.admin,
        )
        Teaching.objects.create(classroom=classroom, teacher=self.teacher)
        self.client.force_login(self.teacher)
        url = reverse(
            "core:class_assignment_create",
            kwargs={"serial": classroom.serial},
        )

        response = self.client.post(
            url,
            {
                "title": "教师作业",
                "content": "题目",
                "question_type": Assignment.QuestionType.SHORT_ANSWER,
                "full_score": "100",
            },
        )

        self.assertEqual(response.status_code, 302)
        assignment = Assignment.objects.get(title="教师作业")
        self.assertEqual(assignment.classroom, classroom)
        self.assertEqual(assignment.created_by, self.teacher)
