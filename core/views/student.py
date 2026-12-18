import uuid

from django.contrib import messages
from django.db.models import Count, Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from classroom.models import Assignment, Classroom, Submission

from ..forms import SubmissionAnswerForm
from ..permissions import StudentRequiredMixin
from .utils import ROLE_LABEL


class StudentClassListView(StudentRequiredMixin, View):
    template_name = "management/student_classes.html"

    def get(self, request):
        classes = (
            Classroom.objects
            .visible_to(request.user)
            .prefetch_related("teachings__teacher")
            .annotate(assignment_count=Count("assignments", distinct=True))
            .order_by("-created_at")
        )
        context = {
            "classes": classes,
            "page_title": "班级列表 · ClassAgent",
            "audience": "student",
            "role_label": ROLE_LABEL["student"],
            "active_nav": "student_classes",
        }
        return render(request, self.template_name, context)


class StudentClassDetailView(StudentRequiredMixin, View):
    template_name = "management/student_class_detail.html"

    def get(self, request, serial):
        classroom = get_object_or_404(
            Classroom.objects
            .visible_to(request.user)
            .prefetch_related("teachings__teacher"),
            serial=serial,
        )
        context = {
            "classroom": classroom,
            "page_title": f"{classroom.name or '未命名班级'} · 班级详情",
            "audience": "student",
            "role_label": ROLE_LABEL["student"],
            "active_nav": "student_classes",
            "student_class_nav": True,
            "student_class_tab": "basics",
        }
        return render(request, self.template_name, context)


class StudentAssignmentListView(StudentRequiredMixin, View):
    template_name = "management/student_assignments.html"

    def get(self, request):
        classrooms = Classroom.objects.visible_to(request.user)
        assignments = (
            Assignment.objects
            .filter(classroom__enrollments__student=request.user)
            .select_related("classroom", "created_by")
            .prefetch_related(
                Prefetch(
                    "submissions",
                    queryset=Submission.objects.filter(student=request.user),
                    to_attr="my_submissions",
                )
            )
            .order_by("-created_at")
        )

        selected_class = None
        class_serial = (request.GET.get("class") or "").strip()
        if class_serial:
            try:
                selected_class = classrooms.get(serial=uuid.UUID(class_serial))
            except (ValueError, Classroom.DoesNotExist):
                selected_class = None
            if selected_class is not None:
                assignments = assignments.filter(classroom=selected_class)

        context = {
            "assignments": assignments,
            "classrooms": classrooms.order_by("-created_at"),
            "selected_class": selected_class,
            "classroom": selected_class,
            "page_title": "作业列表 · ClassAgent",
            "audience": "student",
            "role_label": ROLE_LABEL["student"],
            "active_nav": "student_assignments",
        }
        if selected_class is not None:
            context.update(
                {
                    "student_class_nav": True,
                    "student_class_tab": "assignments",
                }
            )
        return render(request, self.template_name, context)


class StudentAssignmentDetailView(StudentRequiredMixin, View):
    template_name = "management/student_assignment_detail.html"

    @staticmethod
    def _get_assignment(request, assignment_serial):
        return get_object_or_404(
            Assignment.objects.select_related("classroom", "created_by"),
            serial=assignment_serial,
            classroom__enrollments__student=request.user,
        )

    def _context(self, request, assignment, submission, form):
        can_answer = (
            submission is None
            or submission.returned_at is not None
            or (
                submission.graded_at is None
                and assignment.allow_edit_after_submit
            )
        )
        return {
            "assignment": assignment,
            "classroom": assignment.classroom,
            "submission": submission,
            "form": form,
            "can_answer": can_answer,
            "page_title": f"{assignment.title} · 完成作业",
            "audience": "student",
            "role_label": ROLE_LABEL["student"],
            "active_nav": "student_assignments",
            "student_class_nav": True,
            "student_class_tab": "assignments",
        }

    def get(self, request, assignment_serial):
        assignment = self._get_assignment(request, assignment_serial)
        submission = Submission.objects.filter(
            assignment=assignment,
            student=request.user,
        ).select_related("graded_by", "returned_by").first()
        form = SubmissionAnswerForm(
            initial={"answer": submission.answer if submission else ""}
        )
        return render(
            request,
            self.template_name,
            self._context(request, assignment, submission, form),
        )

    def post(self, request, assignment_serial):
        assignment = self._get_assignment(request, assignment_serial)
        submission = Submission.objects.filter(
            assignment=assignment,
            student=request.user,
        ).select_related("graded_by", "returned_by").first()

        if submission is not None:
            if submission.graded_at is not None:
                messages.error(request, "作业已批改，不能修改答案。")
                return redirect(
                    "core:student_assignment_detail",
                    assignment_serial=assignment.serial,
                )
            if (
                submission.returned_at is None
                and not assignment.allow_edit_after_submit
            ):
                messages.error(request, "该作业不允许提交后修改答案。")
                return redirect(
                    "core:student_assignment_detail",
                    assignment_serial=assignment.serial,
                )

        form = SubmissionAnswerForm(request.POST)
        if not form.is_valid():
            return render(
                request,
                self.template_name,
                self._context(request, assignment, submission, form),
            )

        submission, created = Submission.objects.update_or_create(
            assignment=assignment,
            student=request.user,
            defaults={
                "answer": form.cleaned_data["answer"].strip(),
                "returned_at": None,
                "returned_by": None,
                "return_reason": "",
            },
        )
        if created:
            messages.success(request, "作业已提交。")
        else:
            messages.success(request, "答案已更新。")
        return redirect(
            "core:student_assignment_detail",
            assignment_serial=assignment.serial,
        )
