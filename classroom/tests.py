import uuid

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from classroom.models import Assignment, Classroom, Submission
from user.models.enum import UserRole

User = get_user_model()


class AssignmentModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.teacher = User.objects.create_user(
            user_id="assignment-teacher",
            email="assignment-teacher@example.com",
            password="pass12345",
            role=UserRole.TEACHER,
        )
        cls.student = User.objects.create_user(
            user_id="assignment-student",
            email="assignment-student@example.com",
            password="pass12345",
            role=UserRole.STUDENT,
        )
        cls.classroom = Classroom.objects.create(
            serial=uuid.uuid4(),
            name="作业测试班",
            subject="数学",
            term="2026-秋",
            created_by=cls.teacher,
        )

    def test_assignment_defaults(self):
        assignment = Assignment.objects.create(
            classroom=self.classroom,
            title="第一课作业",
            content="请简述勾股定理。",
            created_by=self.teacher,
        )

        self.assertIsInstance(assignment.serial, uuid.UUID)
        self.assertEqual(
            assignment.question_type,
            Assignment.QuestionType.SHORT_ANSWER,
        )
        self.assertEqual(assignment.classroom, self.classroom)
        self.assertEqual(assignment.classroom.assignments.count(), 1)

    def test_submission_stores_answer(self):
        assignment = Assignment.objects.create(
            classroom=self.classroom,
            title="第一课作业",
            created_by=self.teacher,
        )
        submission = Submission.objects.create(
            assignment=assignment,
            student=self.student,
            answer="直角三角形两直角边平方和等于斜边平方。",
        )

        self.assertIsInstance(submission.serial, uuid.UUID)
        self.assertEqual(
            submission.answer,
            "直角三角形两直角边平方和等于斜边平方。",
        )
        self.assertEqual(assignment.submissions.count(), 1)

    def test_submission_grading_defaults_and_values(self):
        assignment = Assignment.objects.create(
            classroom=self.classroom,
            title="第一课作业",
            created_by=self.teacher,
        )
        submission = Submission.objects.create(
            assignment=assignment,
            student=self.student,
            answer="答案",
        )

        self.assertIsNone(submission.score)
        self.assertEqual(submission.feedback, "")
        self.assertIsNone(submission.graded_at)

        submission.score = "88.50"
        submission.feedback = "回答正确。"
        submission.graded_by = self.teacher
        submission.graded_at = timezone.now()
        submission.save()

        submission.refresh_from_db()
        self.assertEqual(str(submission.score), "88.50")
        self.assertEqual(submission.feedback, "回答正确。")
        self.assertEqual(submission.graded_by, self.teacher)
        self.assertIsNotNone(submission.graded_at)

    def test_student_can_submit_once_per_assignment(self):
        assignment = Assignment.objects.create(
            classroom=self.classroom,
            title="第一课作业",
            created_by=self.teacher,
        )
        Submission.objects.create(
            assignment=assignment,
            student=self.student,
            answer="第一次提交",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Submission.objects.create(
                    assignment=assignment,
                    student=self.student,
                    answer="重复提交",
                )

    def test_deleting_classroom_deletes_assignments_and_submissions(self):
        assignment = Assignment.objects.create(
            classroom=self.classroom,
            title="第一课作业",
            created_by=self.teacher,
        )
        Submission.objects.create(
            assignment=assignment,
            student=self.student,
            answer="答案",
        )

        self.classroom.delete()

        self.assertFalse(Assignment.objects.exists())
        self.assertFalse(Submission.objects.exists())
