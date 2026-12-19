from django.contrib import admin

from .models import Assignment, Classroom, Enrollment, Submission, Teaching


@admin.register(Classroom)
class ClassRoomAdmin(admin.ModelAdmin):
    list_display = ("serial", "subject", "term", "created_by", "created_at")
    search_fields = ("serial", "subject", "term")


@admin.register(Teaching)
class TeachingAdmin(admin.ModelAdmin):
    list_display = ("classroom", "teacher", "created_at")
    search_fields = ("classroom__serial", "teacher__user_id")


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("classroom", "student", "created_at")
    search_fields = ("classroom__serial", "student__user_id")


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = (
        "serial",
        "title",
        "classroom",
        "question_type",
        "full_score",
        "allow_edit_after_submit",
        "created_at",
    )
    search_fields = ("serial", "title", "classroom__serial")


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = (
        "serial",
        "assignment",
        "student",
        "score",
        "graded_at",
        "returned_at",
        "created_at",
    )
    search_fields = ("serial", "assignment__serial", "student__user_id")
