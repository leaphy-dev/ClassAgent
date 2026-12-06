import uuid

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from classroom.models import Classroom, Enrollment, Teaching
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

    def test_non_admin_is_redirected(self):
        self.client.force_login(self.student)

        response = self.client.get(reverse("core:classes"))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("core:dashboard"))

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
            reverse("core:class_edit", kwargs={"serial": classroom.serial}),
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
