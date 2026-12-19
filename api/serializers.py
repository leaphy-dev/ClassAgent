from django.contrib.auth import get_user_model
from rest_framework import serializers

from classroom.models import Assignment, Classroom, Submission

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    display_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("serial", "user_id", "display_name", "role")
        read_only_fields = fields

    def get_display_name(self, obj):
        return obj.display_name()


class ClassroomSerializer(serializers.ModelSerializer):
    created_by = UserSerializer(read_only=True)
    teachers = serializers.SerializerMethodField()
    assignment_count = serializers.SerializerMethodField()

    class Meta:
        model = Classroom
        fields = (
            "serial",
            "name",
            "subject",
            "term",
            "created_by",
            "teachers",
            "assignment_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_teachers(self, obj):
        teachings = obj.teachings.all()
        return sorted(
            (
                teaching.teacher.display_name() or teaching.teacher.user_id
                for teaching in teachings
            )
        )

    def get_assignment_count(self, obj):
        count = getattr(obj, "assignment_count", None)
        if count is not None:
            return count
        return obj.assignments.count()


class SubmissionSummarySerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()

    class Meta:
        model = Submission
        fields = (
            "serial",
            "status",
            "answer",
            "score",
            "feedback",
            "returned_at",
            "return_reason",
            "graded_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_status(self, obj):
        if obj.returned_at is not None:
            return "returned"
        if obj.graded_at is not None:
            return "graded"
        return "pending"


class AssignmentSerializer(serializers.ModelSerializer):
    classroom = ClassroomSerializer(read_only=True)
    created_by = UserSerializer(read_only=True)
    question_type_display = serializers.CharField(
        source="get_question_type_display",
        read_only=True,
    )
    my_submission = serializers.SerializerMethodField()
    submission_count = serializers.SerializerMethodField()

    class Meta:
        model = Assignment
        fields = (
            "serial",
            "title",
            "content",
            "question_type",
            "question_type_display",
            "full_score",
            "allow_edit_after_submit",
            "classroom",
            "created_by",
            "my_submission",
            "submission_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_my_submission(self, obj):
        request = self.context.get("request")
        if request is None or not request.user.is_student:
            return None

        submissions = getattr(obj, "my_submissions", None)
        if submissions is not None:
            submission = submissions[0] if submissions else None
        else:
            submission = (
                Submission.objects
                .filter(assignment=obj, student=request.user)
                .first()
            )

        if submission is None:
            return None
        return SubmissionSummarySerializer(
            submission,
            context=self.context,
        ).data

    def get_submission_count(self, obj):
        request = self.context.get("request")
        if (
            request is not None
            and request.user.is_student
        ):
            return None
        count = getattr(obj, "submission_count", None)
        if count is not None:
            return count
        return obj.submissions.count()
