import uuid

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from api.services import ApiService
from classroom.models import Assignment, Classroom, Enrollment, Submission, Teaching
from user.models.enum import UserRole


class ApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()

        cls.admin = User.objects.create_user(
            user_id="admin001",
            email="admin001@example.com",
            password="pass",
            role=UserRole.ADMIN,
        )
        cls.teacher = User.objects.create_user(
            user_id="teacher001",
            email="teacher001@example.com",
            password="pass",
            role=UserRole.TEACHER,
        )
        cls.student = User.objects.create_user(
            user_id="student001",
            email="student001@example.com",
            password="pass",
            role=UserRole.STUDENT,
        )
        cls.outsider = User.objects.create_user(
            user_id="student002",
            email="student002@example.com",
            password="pass",
            role=UserRole.STUDENT,
        )

        cls.classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="Math A",
            subject="Math",
            term="2026-Fall",
            created_by=cls.admin,
        )
        Teaching.objects.create(
            classroom=cls.classroom,
            teacher=cls.teacher,
        )
        Enrollment.objects.create(
            classroom=cls.classroom,
            student=cls.student,
        )

    def auth(self, user):
        issued = ApiService.issue(user=user, name="test")
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {issued.raw}",
        )
        return issued

    def test_me(self):
        self.auth(self.student)

        response = self.client.get(reverse("me"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user_id"], "student001")
        self.assertEqual(response.data["role"], UserRole.STUDENT)

    def test_admin_sees_all_classrooms(self):
        self.auth(self.admin)

        response = self.client.get(reverse("classroom-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0]["serial"],
            str(self.classroom.serial),
        )

    def test_teacher_sees_taught_classrooms(self):
        self.auth(self.teacher)

        response = self.client.get(reverse("classroom-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)

    def test_student_sees_enrolled_classrooms(self):
        self.auth(self.student)

        response = self.client.get(reverse("classroom-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)

    def test_outsider_sees_no_classrooms(self):
        self.auth(self.outsider)

        response = self.client.get(reverse("classroom-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 0)

    def test_outsider_cannot_retrieve_detail(self):
        self.auth(self.outsider)

        response = self.client.get(
            f"/api/v1/classrooms/{self.classroom.serial}/"
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_invalid_token(self):
        self.client.credentials(
            HTTP_AUTHORIZATION="Bearer ca_invalid.invalid",
        )

        response = self.client.get(reverse("me"))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_revoked_token(self):
        issued = self.auth(self.student)
        ApiService.revoke(issued.key)

        response = self.client.get(reverse("me"))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_verify_returns_user(self):
        issued = ApiService.issue(user=self.student, name="verify")

        user = ApiService.verify(issued.raw)

        self.assertEqual(user.pk, self.student.pk)


class AssignmentApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        from django.contrib.auth import get_user_model
        from user.models.enum import UserRole

        User = get_user_model()
        cls.admin = User.objects.create_user(
            user_id="api-admin",
            email="api-admin@example.com",
            password="pass",
            role=UserRole.ADMIN,
        )
        cls.teacher = User.objects.create_user(
            user_id="api-teacher",
            email="api-teacher@example.com",
            password="pass",
            role=UserRole.TEACHER,
        )
        cls.student = User.objects.create_user(
            user_id="api-student",
            email="api-student@example.com",
            password="pass",
            role=UserRole.STUDENT,
        )
        cls.outsider = User.objects.create_user(
            user_id="api-outsider",
            email="api-outsider@example.com",
            password="pass",
            role=UserRole.STUDENT,
        )
        cls.classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="API 教学班",
            subject="数学",
            term="2026-秋",
            created_by=cls.admin,
        )
        cls.other_classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="API 其他班",
            subject="物理",
            term="2026-秋",
            created_by=cls.admin,
        )
        Teaching.objects.create(
            classroom=cls.classroom,
            teacher=cls.teacher,
        )
        Enrollment.objects.create(
            classroom=cls.classroom,
            student=cls.student,
        )
        cls.assignment = Assignment.objects.create(
            classroom=cls.classroom,
            title="API 作业一",
            content="API 题目内容",
            created_by=cls.teacher,
            full_score="100.00",
        )
        cls.other_assignment = Assignment.objects.create(
            classroom=cls.other_classroom,
            title="API 其他班作业",
            content="其他题目",
            created_by=cls.admin,
        )
        cls.submission = Submission.objects.create(
            assignment=cls.assignment,
            student=cls.student,
            answer="学生的 API 答案",
        )

    def auth(self, user):
        issued = ApiService.issue(user=user, name="api-test")
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {issued.raw}",
        )
        return issued

    def test_student_can_open_me(self):
        self.auth(self.student)

        response = self.client.get(reverse("me"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["user_id"], "api-student")

    def test_short_lived_user_token_authenticates_as_user(self):
        from api.tokens import UserTokenService

        token = UserTokenService.issue(self.student)

        response = self.client.get(
            reverse("assignment-list"),
            HTTP_X_CLASSAGENT_USER_TOKEN=token,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0]["my_submission"]["status"],
            "pending",
        )

        response = self.client.get(
            reverse("me"),
            HTTP_X_CLASSAGENT_USER_TOKEN=token,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["user_id"], "api-student")

    def test_invalid_or_inactive_user_token_returns_401(self):
        from api.tokens import UserTokenService

        response = self.client.get(
            reverse("assignment-list"),
            HTTP_X_CLASSAGENT_USER_TOKEN="invalid-token",
        )
        self.assertEqual(response.status_code, 401)

        token = UserTokenService.issue(self.student)
        self.student.is_active = False
        self.student.save(update_fields=["is_active"])

        response = self.client.get(
            reverse("assignment-list"),
            HTTP_X_CLASSAGENT_USER_TOKEN=token,
        )
        self.assertEqual(response.status_code, 401)

    def test_user_token_is_read_only_and_isolated(self):
        from api.tokens import UserTokenService

        token = UserTokenService.issue(self.outsider)

        response = self.client.get(
            reverse("assignment-list"),
            HTTP_X_CLASSAGENT_USER_TOKEN=token,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 0)

        response = self.client.post(
            reverse("assignment-list"),
            {},
            HTTP_X_CLASSAGENT_USER_TOKEN=token,
        )
        self.assertEqual(response.status_code, 405)

    def test_assignment_api_is_read_only(self):
        self.auth(self.student)

        response = self.client.post(reverse("assignment-list"), {})

        self.assertEqual(response.status_code, 405)
    def test_student_lists_only_visible_assignments_with_own_submission(self):
        self.auth(self.student)

        response = self.client.get(reverse("assignment-list"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        item = response.data["results"][0]
        self.assertEqual(item["serial"], str(self.assignment.serial))
        self.assertEqual(item["title"], "API 作业一")
        self.assertEqual(item["classroom"]["name"], "API 教学班")
        self.assertEqual(item["my_submission"]["status"], "pending")
        self.assertEqual(
            item["my_submission"]["answer"],
            "学生的 API 答案",
        )
        self.assertIsNone(item["submission_count"])

    def test_student_classroom_assignments_endpoint(self):
        self.auth(self.student)

        response = self.client.get(
            f"/api/v1/classrooms/{self.classroom.serial}/assignments/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0]["title"],
            "API 作业一",
        )

    def test_student_assignment_detail(self):
        self.auth(self.student)

        response = self.client.get(
            f"/api/v1/assignments/{self.assignment.serial}/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["my_submission"]["answer"], "学生的 API 答案")

    def test_outsider_cannot_see_assignment(self):
        self.auth(self.outsider)

        response = self.client.get(reverse("assignment-list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 0)

        response = self.client.get(
            f"/api/v1/assignments/{self.assignment.serial}/"
        )
        self.assertEqual(response.status_code, 404)

        response = self.client.get(
            f"/api/v1/classrooms/{self.classroom.serial}/assignments/"
        )
        self.assertEqual(response.status_code, 404)

    def test_teacher_sees_assignment_count_for_taught_class(self):
        self.auth(self.teacher)

        response = self.client.get(reverse("assignment-list"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        item = response.data["results"][0]
        self.assertEqual(item["submission_count"], 1)
        self.assertIsNone(item["my_submission"])

    def test_admin_sees_all_assignments_and_filters(self):
        self.auth(self.admin)

        response = self.client.get(reverse("assignment-list"))
        self.assertEqual(response.data["count"], 2)

        response = self.client.get(
            reverse("assignment-list"),
            {"q": "其他班"},
        )
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0]["serial"],
            str(self.other_assignment.serial),
        )

        response = self.client.get(
            reverse("assignment-list"),
            {"classroom": str(self.classroom.serial)},
        )
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0]["serial"],
            str(self.assignment.serial),
        )

        response = self.client.get(
            reverse("classroom-assignments", kwargs={"serial": self.classroom.serial})
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

    def test_invalid_classroom_filter_returns_400(self):
        self.auth(self.admin)

        response = self.client.get(
            reverse("assignment-list"),
            {"classroom": "not-a-uuid"},
        )

        self.assertEqual(response.status_code, 400)

    def test_classroom_includes_teachers_and_assignment_count(self):
        self.auth(self.student)

        response = self.client.get(reverse("classroom-list"))

        self.assertEqual(response.status_code, 200)
        item = response.data["results"][0]
        self.assertEqual(item["assignment_count"], 1)
        self.assertEqual(item["teachers"], ["api-teacher"])
