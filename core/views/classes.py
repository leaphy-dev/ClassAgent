import json
import uuid
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db import transaction
from django.db.models import Avg, Count, Prefetch, Q
from django.db.models.functions import Concat
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, ListView, UpdateView

from assistant.dify import DifyClient, DifyError
from classroom.models import Assignment, Classroom, Enrollment, Submission, Teaching
from user.models.enum import UserRole

from ..forms import (
    AssignmentForm,
    ClassroomForm,
    GradeSubmissionForm,
    MemberAddForm,
    ReturnSubmissionForm,
    SubmissionAnswerForm,
)
from ..models import AISuggestionLog
from ..notifications import AssignmentNotificationService
from ..permissions import (
    AdminRequiredMixin,
    ClassroomViewerRequiredMixin,
    TeacherOrAdminRequiredMixin,
)
from .mixins import ManagementContextMixin
from .utils import ROLE_LABEL


class ClassroomListView(ClassroomViewerRequiredMixin, ManagementContextMixin, ListView):
    model = Classroom
    template_name = "management/classes.html"
    context_object_name = "classes"
    paginate_by = 20
    active_nav = "classes"

    def get(self, request, *args, **kwargs):
        if request.user.is_student:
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
                "active_nav": "classes",
            }
            return render(request, "management/student_classes.html", context)
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        queryset = (
            Classroom.objects
            .visible_to(self.request.user)
            .select_related("created_by")
            .prefetch_related("teachings__teacher")
            .annotate(student_count=Count("enrollments", distinct=True))
            .order_by("-created_at")
        )

        keyword = (self.request.GET.get("q") or "").strip()
        if keyword:
            filters = (
                Q(name__icontains=keyword)
                | Q(subject__icontains=keyword)
                | Q(term__icontains=keyword)
            )
            try:
                filters |= Q(serial=uuid.UUID(keyword))
            except (ValueError, AttributeError):
                pass
            queryset = queryset.filter(filters)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "page_title": "班级管理 · ClassAgent",
                "q": (self.request.GET.get("q") or "").strip(),
            }
        )
        return context


class ClassroomCreateView(AdminRequiredMixin, ManagementContextMixin, CreateView):
    model = Classroom
    form_class = ClassroomForm
    template_name = "management/class_form.html"
    active_nav = "classes"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "page_title": "新建班级 · ClassAgent",
                "form_title": "新建班级",
                "form_lede": "填写班级基本信息。创建后可以继续添加任课教师和学生。",
                "cancel_url": reverse("core:classes"),
            }
        )
        return context

    def form_valid(self, form):
        classroom = form.save(commit=False)
        classroom.serial = uuid.uuid4()
        classroom.created_by = self.request.user
        classroom.save()

        messages.success(self.request, f"班级「{classroom.name}」已创建。")
        return redirect("core:class_members", serial=classroom.serial)


class ClassroomDetailView(ClassroomViewerRequiredMixin, View):
    template_name = "management/class_form.html"

    @staticmethod
    def _get_classroom(request, serial):
        return get_object_or_404(
            Classroom.objects.visible_to(request.user),
            serial=serial,
        )

    def _staff_context(self, request, classroom, form):
        audience = "admin" if request.user.is_admin else "teacher"
        return {
            "classroom": classroom,
            "form": form,
            "page_title": f"班级基本信息 · {classroom.name}",
            "form_title": "班级基本信息",
            "form_lede": "维护班级名称、科目与学期。",
            "cancel_url": reverse("core:classes"),
            "audience": audience,
            "role_label": ROLE_LABEL[audience],
            "active_nav": "classes",
            "class_nav": True,
            "class_nav_active": "basics",
        }

    def get(self, request, serial):
        if request.user.is_student:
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
                "active_nav": "classes",
                "student_class_nav": True,
                "student_class_tab": "basics",
            }
            return render(
                request,
                "management/student_class_detail.html",
                context,
            )

        classroom = self._get_classroom(request, serial)
        return render(
            request,
            self.template_name,
            self._staff_context(
                request,
                classroom,
                ClassroomForm(instance=classroom),
            ),
        )

    def post(self, request, serial):
        if request.user.is_student:
            return redirect("core:class_detail", serial=serial)

        classroom = self._get_classroom(request, serial)
        form = ClassroomForm(request.POST, instance=classroom)
        if not form.is_valid():
            return render(
                request,
                self.template_name,
                self._staff_context(request, classroom, form),
            )

        form.save()
        messages.success(request, "班级信息已更新。")
        return redirect("core:classes")


class ClassroomMembersView(TeacherOrAdminRequiredMixin, View):
    template_name = "management/class_members.html"

    @staticmethod
    def _get_classroom(request, serial):
        return get_object_or_404(
            Classroom.objects.visible_to(request.user),
            serial=serial,
        )

    def _context(self, classroom, teacher_form=None, student_form=None):
        teachers = (
            Teaching.objects
            .filter(classroom=classroom)
            .select_related("teacher")
            .order_by("teacher__user_id")
        )
        students = (
            Enrollment.objects
            .filter(classroom=classroom)
            .select_related("student")
            .order_by("student__user_id")
        )

        teacher_form = teacher_form or MemberAddForm(
            role=UserRole.TEACHER,
            exclude_ids=teachers.values_list("teacher_id", flat=True),
        )
        student_form = student_form or MemberAddForm(
            role=UserRole.STUDENT,
            exclude_ids=students.values_list("student_id", flat=True),
        )

        audience = "admin" if self.request.user.is_admin else "teacher"

        return {
            "classroom": classroom,
            "teachers": teachers,
            "students": students,
            "teacher_form": teacher_form,
            "student_form": student_form,
            "teacher_available": teacher_form.fields["members"].queryset.count(),
            "student_available": student_form.fields["members"].queryset.count(),
            "page_title": f"{classroom.name} · 班级成员",
            "audience": audience,
            "role_label": ROLE_LABEL[audience],
            "active_nav": "classes",
            "class_nav": True,
            "class_nav_active": "members",
        }

    def get(self, request, serial):
        classroom = self._get_classroom(request, serial)
        return render(request, self.template_name, self._context(classroom))

    def post(self, request, serial):
        classroom = self._get_classroom(request, serial)
        action = request.POST.get("action")

        if action == "add_teachers":
            self._add_members(request, classroom, UserRole.TEACHER)
        elif action == "add_students":
            self._add_members(request, classroom, UserRole.STUDENT)
        elif action == "remove_teachers":
            self._remove_member(request, classroom, UserRole.TEACHER)
        elif action == "remove_students":
            self._remove_member(request, classroom, UserRole.STUDENT)
        else:
            messages.error(request, "未知的成员操作。")

        return redirect("core:class_members", serial=classroom.serial)

    @staticmethod
    def _member_name(member):
        return member.display_name() or member.user_id

    def _add_members(self, request, classroom, role):
        is_teacher = role == UserRole.TEACHER

        if is_teacher:
            exclude_ids = Teaching.objects.filter(
                classroom=classroom
            ).values_list("teacher_id", flat=True)
        else:
            exclude_ids = Enrollment.objects.filter(
                classroom=classroom
            ).values_list("student_id", flat=True)

        form = MemberAddForm(
            request.POST,
            role=role,
            exclude_ids=exclude_ids,
        )

        if not form.is_valid():
            messages.error(request, "请选择有效的成员。")
            return

        added = 0
        skipped = []

        with transaction.atomic():
            for member in form.cleaned_data["members"]:
                if is_teacher:
                    if Enrollment.objects.filter(
                        classroom=classroom,
                        student=member,
                    ).exists():
                        skipped.append(self._member_name(member))
                        continue
                    _, created = Teaching.objects.get_or_create(
                        classroom=classroom,
                        teacher=member,
                    )
                else:
                    if Teaching.objects.filter(
                        classroom=classroom,
                        teacher=member,
                    ).exists():
                        skipped.append(self._member_name(member))
                        continue
                    _, created = Enrollment.objects.get_or_create(
                        classroom=classroom,
                        student=member,
                    )

                if created:
                    added += 1

        label = "教师" if is_teacher else "学生"
        if added:
            messages.success(request, f"已添加 {added} 位{label}。")
        else:
            messages.info(request, f"没有新增{label}。")
        if skipped:
            messages.warning(
                request,
                "以下成员已在班级中承担另一种角色，未添加："
                + "、".join(skipped),
            )

    def _remove_member(self, request, classroom, role):
        raw_id = request.POST.get("member_id")
        try:
            member_id = uuid.UUID(str(raw_id))
        except (TypeError, ValueError, AttributeError):
            messages.error(request, "成员参数无效。")
            return

        if role == UserRole.TEACHER:
            deleted, _ = Teaching.objects.filter(
                classroom=classroom,
                teacher_id=member_id,
            ).delete()
            label = "教师"
        else:
            deleted, _ = Enrollment.objects.filter(
                classroom=classroom,
                student_id=member_id,
            ).delete()
            label = "学生"

        if deleted:
            messages.success(request, f"已移除该{label}。")
        else:
            messages.warning(request, "该成员不在班级中。")


class ClassroomAssignmentsView(ClassroomViewerRequiredMixin, View):
    template_name = "management/class_assignments.html"

    @staticmethod
    def _get_classroom(request, serial):
        return get_object_or_404(
            Classroom.objects.visible_to(request.user),
            serial=serial,
        )

    def get(self, request, serial):
        classroom = self._get_classroom(request, serial)

        if request.user.is_student:
            assignments = (
                Assignment.objects
                .filter(classroom=classroom)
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
            context = {
                "classroom": classroom,
                "selected_class": classroom,
                "assignments": assignments,
                "page_title": f"作业列表 · {classroom.name}",
                "audience": "student",
                "role_label": ROLE_LABEL["student"],
                "active_nav": "classes",
                "student_class_nav": True,
                "student_class_tab": "assignments",
            }
            return render(request, "management/student_assignments.html", context)

        assignments = (
            Assignment.objects
            .filter(classroom=classroom)
            .select_related("created_by")
            .annotate(
                submission_count=Count("submissions", distinct=True),
                average_score=Avg("submissions__score"),
            )
            .order_by("-created_at")
        )
        audience = "admin" if request.user.is_admin else "teacher"
        context = {
            "classroom": classroom,
            "assignments": assignments,
            "page_title": f"作业列表 · {classroom.name}",
            "audience": audience,
            "role_label": ROLE_LABEL[audience],
            "active_nav": "classes",
            "class_nav": True,
            "class_nav_active": "assignments",
        }
        return render(request, self.template_name, context)


class ClassroomAssignmentCreateView(TeacherOrAdminRequiredMixin, View):
    template_name = "management/class_assignment_form.html"

    @staticmethod
    def _get_classroom(request, serial):
        return get_object_or_404(
            Classroom.objects.visible_to(request.user),
            serial=serial,
        )

    def _context(self, request, classroom, form):
        audience = "admin" if request.user.is_admin else "teacher"
        return {
            "classroom": classroom,
            "form": form,
            "page_title": f"布置作业 · {classroom.name}",
            "audience": audience,
            "role_label": ROLE_LABEL[audience],
            "active_nav": "classes",
            "class_nav": True,
            "class_nav_active": "assignments",
            "class_nav_back": "assignments",
        }

    def get(self, request, serial):
        classroom = self._get_classroom(request, serial)
        return render(
            request,
            self.template_name,
            self._context(request, classroom, AssignmentForm()),
        )

    def post(self, request, serial):
        classroom = self._get_classroom(request, serial)
        form = AssignmentForm(request.POST)

        if not form.is_valid():
            return render(
                request,
                self.template_name,
                self._context(request, classroom, form),
            )

        assignment = form.save(commit=False)
        assignment.classroom = classroom
        assignment.created_by = request.user
        assignment.save()

        assignment_url = AssignmentNotificationService.build_action_url(
            request,
            reverse(
                "core:class_assignment_detail",
                kwargs={
                    "serial": classroom.serial,
                    "assignment_serial": assignment.serial,
                },
            )
        )
        AssignmentNotificationService.notify_assignment_published(
            assignment,
            assignment_url,
        )

        messages.success(request, f"作业「{assignment.title}」已布置。")
        return redirect("core:class_assignments", serial=classroom.serial)


class ClassroomAssignmentUpdateView(TeacherOrAdminRequiredMixin, View):
    template_name = "management/class_assignment_form.html"

    @staticmethod
    def _get_classroom_and_assignment(request, serial, assignment_serial):
        classroom = get_object_or_404(
            Classroom.objects.visible_to(request.user),
            serial=serial,
        )
        assignment = get_object_or_404(
            Assignment,
            serial=assignment_serial,
            classroom=classroom,
        )
        return classroom, assignment

    def _context(self, request, classroom, assignment, form):
        audience = "admin" if request.user.is_admin else "teacher"
        return {
            "classroom": classroom,
            "assignment": assignment,
            "form": form,
            "page_title": f"编辑作业 · {assignment.title}",
            "audience": audience,
            "role_label": ROLE_LABEL[audience],
            "active_nav": "classes",
            "class_nav": True,
            "class_nav_active": "assignments",
            "class_nav_back": "assignment_detail",
        }

    def get(self, request, serial, assignment_serial):
        classroom, assignment = self._get_classroom_and_assignment(
            request,
            serial,
            assignment_serial,
        )
        return render(
            request,
            self.template_name,
            self._context(
                request,
                classroom,
                assignment,
                AssignmentForm(instance=assignment),
            ),
        )

    def post(self, request, serial, assignment_serial):
        classroom, assignment = self._get_classroom_and_assignment(
            request,
            serial,
            assignment_serial,
        )
        form = AssignmentForm(request.POST, instance=assignment)

        if not form.is_valid():
            return render(
                request,
                self.template_name,
                self._context(request, classroom, assignment, form),
            )

        assignment = form.save()
        messages.success(request, f"作业「{assignment.title}」已更新。")
        return redirect(
            "core:class_assignment_detail",
            serial=classroom.serial,
            assignment_serial=assignment.serial,
        )


class ClassroomAssignmentDeleteView(TeacherOrAdminRequiredMixin, View):
    template_name = "management/class_assignment_delete.html"

    @staticmethod
    def _get_classroom_and_assignment(request, serial, assignment_serial):
        classroom = get_object_or_404(
            Classroom.objects.visible_to(request.user),
            serial=serial,
        )
        assignment = get_object_or_404(
            Assignment.objects.select_related("created_by"),
            serial=assignment_serial,
            classroom=classroom,
        )
        return classroom, assignment

    def _context(self, request, classroom, assignment):
        audience = "admin" if request.user.is_admin else "teacher"
        return {
            "classroom": classroom,
            "assignment": assignment,
            "submission_count": assignment.submissions.count(),
            "page_title": f"删除作业 · {assignment.title}",
            "audience": audience,
            "role_label": ROLE_LABEL[audience],
            "active_nav": "classes",
            "class_nav": True,
            "class_nav_active": "assignments",
            "class_nav_back": "assignments",
        }

    def get(self, request, serial, assignment_serial):
        classroom, assignment = self._get_classroom_and_assignment(
            request,
            serial,
            assignment_serial,
        )
        return render(
            request,
            self.template_name,
            self._context(request, classroom, assignment),
        )

    def post(self, request, serial, assignment_serial):
        classroom, assignment = self._get_classroom_and_assignment(
            request,
            serial,
            assignment_serial,
        )
        if request.POST.get("confirm") != "yes":
            messages.error(request, "请勾选确认删除。")
            return redirect(
                "core:class_assignment_delete",
                serial=classroom.serial,
                assignment_serial=assignment.serial,
            )

        title = assignment.title
        assignment.delete()
        messages.success(request, f"作业「{title}」已删除。")
        return redirect("core:class_assignments", serial=classroom.serial)


class ClassroomAssignmentDetailView(ClassroomViewerRequiredMixin, View):
    template_name = "management/class_assignment_detail.html"
    student_template_name = "management/student_assignment_detail.html"

    @staticmethod
    def _get_classroom_and_assignment(request, serial, assignment_serial):
        classroom = get_object_or_404(
            Classroom.objects.visible_to(request.user),
            serial=serial,
        )
        assignment = get_object_or_404(
            Assignment.objects.select_related("created_by"),
            serial=assignment_serial,
            classroom=classroom,
        )
        return classroom, assignment

    def _student_context(self, request, classroom, assignment, submission, form):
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
            "classroom": classroom,
            "submission": submission,
            "form": form,
            "can_answer": can_answer,
            "page_title": f"{assignment.title} · 完成作业",
            "audience": "student",
            "role_label": ROLE_LABEL["student"],
            "active_nav": "classes",
            "student_class_nav": True,
            "student_class_tab": "assignments",
            "student_assignment_detail": True,
        }

    @staticmethod
    def _get_student_submission(request, assignment):
        return (
            Submission.objects
            .filter(assignment=assignment, student=request.user)
            .select_related("graded_by", "returned_by")
            .first()
        )

    def _context(self, request, classroom, assignment):
        q = (request.GET.get("q") or "").strip()
        status = (request.GET.get("status") or "").strip()
        if status not in {"graded", "pending"}:
            status = ""

        base_queryset = (
            Submission.objects
            .filter(assignment=assignment)
            .select_related("student", "graded_by")
            .annotate(
                student_full_name=Concat(
                    "student__last_name",
                    "student__first_name",
                )
            )
        )

        submissions = base_queryset
        if status == "graded":
            submissions = submissions.filter(graded_at__isnull=False)
        elif status == "pending":
            submissions = submissions.filter(graded_at__isnull=True)

        if q:
            submissions = submissions.filter(
                Q(student__user_id__icontains=q)
                | Q(student_full_name__icontains=q)
                | Q(student__first_name__icontains=q)
                | Q(student__last_name__icontains=q)
            )

        audience = "admin" if request.user.is_admin else "teacher"
        return {
            "classroom": classroom,
            "assignment": assignment,
            "submissions": submissions.order_by("student__user_id"),
            "total_count": base_queryset.count(),
            "graded_count": base_queryset.filter(
                graded_at__isnull=False
            ).count(),
            "pending_count": base_queryset.filter(
                graded_at__isnull=True
            ).count(),
            "average_score": base_queryset.filter(
                score__isnull=False
            ).aggregate(average=Avg("score"))["average"],
            "q": q,
            "status": status,
            "page_title": f"{assignment.title} · 作业查看",
            "audience": audience,
            "role_label": ROLE_LABEL[audience],
            "active_nav": "classes",
            "class_nav": True,
            "class_nav_active": "assignments",
            "class_nav_back": "assignments",
        }

    def get(self, request, serial, assignment_serial):
        classroom, assignment = self._get_classroom_and_assignment(
            request,
            serial,
            assignment_serial,
        )
        if request.user.is_student:
            submission = self._get_student_submission(request, assignment)
            form = SubmissionAnswerForm(
                initial={"answer": submission.answer if submission else ""}
            )
            return render(
                request,
                self.student_template_name,
                self._student_context(
                    request,
                    classroom,
                    assignment,
                    submission,
                    form,
                ),
            )
        return render(
            request,
            self.template_name,
            self._context(request, classroom, assignment),
        )

    def post(self, request, serial, assignment_serial):
        classroom, assignment = self._get_classroom_and_assignment(
            request,
            serial,
            assignment_serial,
        )
        if not request.user.is_student:
            return redirect(
                "core:class_assignment_detail",
                serial=classroom.serial,
                assignment_serial=assignment.serial,
            )

        submission = self._get_student_submission(request, assignment)
        if submission is not None:
            if submission.graded_at is not None:
                messages.error(request, "作业已批改，不能修改答案。")
                return redirect(
                    "core:class_assignment_detail",
                    serial=classroom.serial,
                    assignment_serial=assignment.serial,
                )
            if (
                submission.returned_at is None
                and not assignment.allow_edit_after_submit
            ):
                messages.error(request, "该作业不允许提交后修改答案。")
                return redirect(
                    "core:class_assignment_detail",
                    serial=classroom.serial,
                    assignment_serial=assignment.serial,
                )

        form = SubmissionAnswerForm(request.POST)
        if not form.is_valid():
            return render(
                request,
                self.student_template_name,
                self._student_context(
                    request,
                    classroom,
                    assignment,
                    submission,
                    form,
                ),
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
            "core:class_assignment_detail",
            serial=classroom.serial,
            assignment_serial=assignment.serial,
        )


class AssignmentListView(ClassroomViewerRequiredMixin, View):
    template_name = "management/student_assignments.html"

    def get(self, request):
        if request.user.is_student:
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
            audience = "student"
        else:
            assignments = (
                Assignment.objects
                .filter(classroom__in=Classroom.objects.visible_to(request.user))
                .select_related("classroom", "created_by")
                .annotate(
                    submission_count=Count("submissions", distinct=True),
                    average_score=Avg("submissions__score"),
                )
                .order_by("-created_at")
            )
            audience = "admin" if request.user.is_admin else "teacher"
        context = {
            "assignments": assignments,
            "selected_class": None,
            "page_title": "作业列表 · ClassAgent",
            "audience": audience,
            "role_label": ROLE_LABEL[audience],
            "active_nav": "assignments",
        }
        return render(request, self.template_name, context)


class ClassroomSubmissionDetailView(TeacherOrAdminRequiredMixin, View):
    template_name = "management/class_submission_detail.html"

    @staticmethod
    def _get_objects(request, serial, assignment_serial, submission_serial):
        classroom = get_object_or_404(
            Classroom.objects.visible_to(request.user),
            serial=serial,
        )
        assignment = get_object_or_404(
            Assignment.objects.select_related("created_by", "classroom"),
            serial=assignment_serial,
            classroom=classroom,
        )
        submission = get_object_or_404(
            Submission.objects.select_related("student", "graded_by", "returned_by"),
            serial=submission_serial,
            assignment=assignment,
        )
        return classroom, assignment, submission

    def _context(self, request, classroom, assignment, submission, form, return_form=None):
        audience = "admin" if request.user.is_admin else "teacher"
        return {
            "classroom": classroom,
            "assignment": assignment,
            "submission": submission,
            "form": form,
            "return_form": return_form or ReturnSubmissionForm(),
            "page_title": f"批改 · {submission.student.display_name}",
            "audience": audience,
            "role_label": ROLE_LABEL[audience],
            "active_nav": "classes",
            "class_nav": True,
            "class_nav_active": "assignments",
            "class_nav_back": "assignment_detail",
        }

    def get(self, request, serial, assignment_serial, submission_serial):
        classroom, assignment, submission = self._get_objects(
            request,
            serial,
            assignment_serial,
            submission_serial,
        )
        form = GradeSubmissionForm(
            initial={
                "score": submission.score,
                "feedback": submission.feedback,
            },
            max_score=assignment.full_score,
        )
        return render(
            request,
            self.template_name,
            self._context(request, classroom, assignment, submission, form),
        )

    def post(self, request, serial, assignment_serial, submission_serial):
        classroom, assignment, submission = self._get_objects(
            request,
            serial,
            assignment_serial,
            submission_serial,
        )

        if request.POST.get("action") == "return_submission":
            return_form = ReturnSubmissionForm(request.POST)
            if not return_form.is_valid():
                grade_form = GradeSubmissionForm(
                    initial={
                        "score": submission.score,
                        "feedback": submission.feedback,
                    },
                    max_score=assignment.full_score,
                )
                return render(
                    request,
                    self.template_name,
                    self._context(
                        request,
                        classroom,
                        assignment,
                        submission,
                        grade_form,
                        return_form,
                    ),
                )

            submission.returned_at = timezone.now()
            submission.returned_by = request.user
            submission.return_reason = return_form.cleaned_data["reason"].strip()
            submission.score = None
            submission.feedback = ""
            submission.graded_by = None
            submission.graded_at = None
            submission.save(
                update_fields=[
                    "returned_at",
                    "returned_by",
                    "return_reason",
                    "score",
                    "feedback",
                    "graded_by",
                    "graded_at",
                    "updated_at",
                ]
            )
            assignment_url = AssignmentNotificationService.build_action_url(
                request,
                reverse(
                    "core:class_assignment_detail",
                    kwargs={
                        "serial": classroom.serial,
                        "assignment_serial": assignment.serial,
                    },
                ),
            )
            AssignmentNotificationService.notify_submission_returned(
                assignment,
                submission,
                assignment_url,
            )

            messages.success(request, "作业已打回，学生可重新提交。")
            return redirect(
                "core:class_assignment_detail",
                serial=classroom.serial,
                assignment_serial=assignment.serial,
            )

        form = GradeSubmissionForm(
            request.POST,
            max_score=assignment.full_score,
        )

        if not form.is_valid():
            return render(
                request,
                self.template_name,
                self._context(request, classroom, assignment, submission, form),
            )

        submission.score = form.cleaned_data["score"]
        submission.feedback = form.cleaned_data["feedback"].strip()
        submission.graded_by = request.user
        submission.graded_at = timezone.now()
        submission.returned_at = None
        submission.returned_by = None
        submission.return_reason = ""
        submission.save(
            update_fields=[
                "score",
                "feedback",
                "graded_by",
                "graded_at",
                "returned_at",
                "returned_by",
                "return_reason",
                "updated_at",
            ]
        )

        assignment_url = AssignmentNotificationService.build_action_url(
            request,
            reverse(
                "core:class_assignment_detail",
                kwargs={
                    "serial": classroom.serial,
                    "assignment_serial": assignment.serial,
                },
            )
        )
        AssignmentNotificationService.notify_submission_graded(
            assignment,
            submission,
            assignment_url,
        )

        messages.success(request, "批改结果已保存。")
        return redirect(
            "core:class_assignment_detail",
            serial=classroom.serial,
            assignment_serial=assignment.serial,
        )


class ClassroomAssignmentAIGenerateView(TeacherOrAdminRequiredMixin, View):
    @staticmethod
    def _error(detail, status):
        return JsonResponse(
            {"detail": detail},
            status=status,
            json_dumps_params={"ensure_ascii": False},
        )

    def post(self, request, serial):
        classroom = get_object_or_404(
            Classroom.objects.visible_to(request.user),
            serial=serial,
        )

        if not request.content_type or not request.content_type.startswith(
            "application/json"
        ):
            return self._error("请求必须是 JSON。", 400)

        try:
            payload = json.loads(request.body.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            return self._error("请求体不是有效的 JSON。", 400)

        if not isinstance(payload, dict):
            return self._error("请求体格式无效。", 400)

        requirement = str(payload.get("requirement") or "").strip()
        if not requirement:
            return self._error("请填写出题要求。", 400)
        if len(requirement) > 500:
            return self._error("出题要求最多 500 字。", 400)

        title = str(payload.get("title") or "").strip()
        if len(title) > 128:
            return self._error("作业标题最多 128 字。", 400)

        # AI作业生成请求体
        inputs = {
            "title": title,
            "subject": classroom.subject or "",
            "term": classroom.term or "",
            "class_name": classroom.name or "",
            "question_type": Assignment.QuestionType.SHORT_ANSWER.label,
            "requirement": requirement,
        }

        try:
            client = DifyClient.for_workflow("assignment_generate")
            outputs = client.run_workflow(
                inputs=inputs,
                user=f"ca-{request.user.pk}",
            )
        except DifyError as exc:
            if exc.code == "disabled":
                return self._error("智能体已关闭，请联系管理员。", 503)
            if exc.code == "not_configured":
                return self._error("AI 出题工作流尚未配置，请联系管理员。", 503)
            return self._error(f"AI 出题失败：{exc}", 502)
        except Exception:
            return self._error("AI 出题失败，请稍后重试。", 502)

        content = str(outputs.get("content") or "").strip()
        if not content:
            return self._error("工作流未返回题目内容。", 502)

        suggestion = AISuggestionLog.objects.create(
            user=request.user,
            kind=AISuggestionLog.Kind.ASSIGNMENT_GENERATE,
        )
        return JsonResponse(
            {
                "content": content,
                "suggestion_id": str(suggestion.serial),
                "accept_url": reverse(
                    "core:ai_suggestion_accept",
                    kwargs={"serial": suggestion.serial},
                ),
            },
            json_dumps_params={"ensure_ascii": False},
        )


class ClassroomSubmissionAIGradeView(TeacherOrAdminRequiredMixin, View):
    @staticmethod
    def _error(detail, status):
        return JsonResponse(
            {"detail": detail},
            status=status,
            json_dumps_params={"ensure_ascii": False},
        )

    def post(self, request, serial, assignment_serial, submission_serial):
        classroom, assignment, submission = (
            ClassroomSubmissionDetailView._get_objects(
                request,
                serial,
                assignment_serial,
                submission_serial,
            )
        )

        if not request.content_type or not request.content_type.startswith(
            "application/json"
        ):
            return self._error("请求必须是 JSON。", 400)

        try:
            payload = json.loads(request.body.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            return self._error("请求体不是有效的 JSON。", 400)

        if not isinstance(payload, dict):
            return self._error("请求体格式无效。", 400)

        requirement = str(payload.get("requirement") or "").strip()
        if len(requirement) > 500:
            return self._error("批改要求最多 500 字。", 400)

        student_name = (
            submission.student.display_name()
            or submission.student.user_id
        )
        inputs = {
            "title": assignment.title or "",
            "content": assignment.content or "",
            "subject": classroom.subject or "",
            "term": classroom.term or "",
            "class_name": classroom.name or "",
            "question_type": assignment.get_question_type_display(),
            "student": student_name,
            "student_id": submission.student.user_id or "",
            "answer": submission.answer or "",
            "full_score": str(assignment.full_score),
            "requirement": requirement,
        }

        try:
            client = DifyClient.for_workflow("assignment_grade")
            outputs = client.run_workflow(
                inputs=inputs,
                user=f"ca-{request.user.pk}",
            )
        except DifyError as exc:
            if exc.code == "disabled":
                return self._error("智能体已关闭，请联系管理员。", 503)
            if exc.code == "not_configured":
                return self._error("AI 批改工作流尚未配置，请联系管理员。", 503)
            return self._error(f"AI 批改失败：{exc}", 502)
        except Exception:
            return self._error("AI 批改失败，请稍后重试。", 502)

        raw_score = str(outputs.get("score") or "").strip()
        try:
            score = Decimal(raw_score)
        except (InvalidOperation, ValueError, TypeError):
            return self._error("工作流未返回有效的批改得分。", 502)
        if (
            not score.is_finite()
            or score < 0
            or score > Decimal("999.99")
        ):
            return self._error("工作流返回的批改得分超出范围。", 502)
        if score > assignment.full_score:
            return self._error("工作流返回的批改得分超过作业满分。", 502)

        feedback = str(outputs.get("feedback") or "").strip()
        suggestion = AISuggestionLog.objects.create(
            user=request.user,
            kind=AISuggestionLog.Kind.SUBMISSION_GRADE,
        )
        return JsonResponse(
            {
                "score": str(score.quantize(Decimal("0.01"))),
                "feedback": feedback,
                "suggestion_id": str(suggestion.serial),
                "accept_url": reverse(
                    "core:ai_suggestion_accept",
                    kwargs={"serial": suggestion.serial},
                ),
            },
            json_dumps_params={"ensure_ascii": False},
        )
