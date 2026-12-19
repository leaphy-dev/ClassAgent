import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from user.models.enum import UserRole

from .classroom import Classroom


class Assignment(models.Model):
    """One assignment belongs to one class room."""

    class QuestionType(models.TextChoices):
        SHORT_ANSWER = "short_answer", "简答题"

    serial = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        verbose_name="作业 UUID",
        db_column="serial",
        editable=False,
    )
    classroom = models.ForeignKey(
        to=Classroom,
        db_column="classroom",
        on_delete=models.CASCADE,
        related_name="assignments",
        verbose_name="class room",
    )
    title = models.CharField(
        "title",
        max_length=128,
    )
    content = models.TextField(
        "content",
        blank=True,
    )
    question_type = models.CharField(
        "question type",
        max_length=32,
        choices=QuestionType.choices,
        default=QuestionType.SHORT_ANSWER,
    )
    allow_edit_after_submit = models.BooleanField(
        "allow edit after submit",
        db_column="allow_edit_after_submit",
        default=True,
        help_text="Whether students may modify an answer after submitting.",
    )
    full_score = models.DecimalField(
        "full score",
        db_column="full_score",
        max_digits=5,
        decimal_places=2,
        default=Decimal("100.00"),
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Maximum score used as reference when grading.",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        db_column="created_by",
        on_delete=models.PROTECT,
        related_name="created_assignments",
        verbose_name="created by",
    )
    created_at = models.DateTimeField(
        "created at",
        db_column="created_at",
        auto_now_add=True,
    )
    updated_at = models.DateTimeField(
        "updated at",
        db_column="updated_at",
        auto_now=True,
    )

    class Meta:
        verbose_name = "assignment"
        verbose_name_plural = "assignments"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.title} ({self.classroom_id})"


class Submission(models.Model):
    """Student <-> assignment. Stores the student's answer."""

    serial = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        verbose_name="提交 UUID",
        db_column="serial",
        editable=False,
    )
    assignment = models.ForeignKey(
        to=Assignment,
        db_column="assignment",
        on_delete=models.CASCADE,
        related_name="submissions",
        verbose_name="assignment",
    )
    student = models.ForeignKey(
        to=settings.AUTH_USER_MODEL,
        db_column="student",
        on_delete=models.CASCADE,
        related_name="submissions",
        verbose_name="student",
        limit_choices_to={"role": UserRole.STUDENT},
    )
    answer = models.TextField(
        "answer",
        blank=True,
    )
    score = models.DecimalField(
        "score",
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
    )
    feedback = models.TextField(
        "feedback",
        blank=True,
    )
    graded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        db_column="graded_by",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="graded_submissions",
        verbose_name="graded by",
    )
    graded_at = models.DateTimeField(
        "graded at",
        db_column="graded_at",
        null=True,
        blank=True,
    )
    returned_at = models.DateTimeField(
        "returned at",
        db_column="returned_at",
        null=True,
        blank=True,
    )
    returned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        db_column="returned_by",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="returned_submissions",
        verbose_name="returned by",
    )
    return_reason = models.TextField(
        "return reason",
        db_column="return_reason",
        blank=True,
    )
    created_at = models.DateTimeField(
        "created at",
        db_column="created_at",
        auto_now_add=True,
    )
    updated_at = models.DateTimeField(
        "updated at",
        db_column="updated_at",
        auto_now=True,
    )

    class Meta:
        verbose_name = "submission"
        verbose_name_plural = "submissions"
        constraints = [
            models.UniqueConstraint(
                fields=["assignment", "student"],
                name="uniq_submission_assignment_student",
            )
        ]

    def __str__(self) -> str:
        return f"{self.assignment_id} - {self.student_id}"
