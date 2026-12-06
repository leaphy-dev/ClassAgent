import uuid

from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, ListView, UpdateView

from classroom.models import Classroom, Enrollment, Teaching
from user.models.enum import UserRole

from ..forms import ClassroomForm, MemberAddForm
from ..permissions import AdminRequiredMixin
from .mixins import ManagementContextMixin
from .utils import ROLE_LABEL


class ClassroomListView(AdminRequiredMixin, ManagementContextMixin, ListView):
    model = Classroom
    template_name = "management/classes.html"
    context_object_name = "classes"
    paginate_by = 20
    active_nav = "classes"

    def get_queryset(self):
        queryset = (
            Classroom.objects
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


class ClassroomUpdateView(AdminRequiredMixin, ManagementContextMixin, UpdateView):
    model = Classroom
    form_class = ClassroomForm
    template_name = "management/class_form.html"
    context_object_name = "classroom"
    slug_field = "serial"
    slug_url_kwarg = "serial"
    active_nav = "classes"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "page_title": f"编辑 {self.object.name} · ClassAgent",
                "form_title": f"编辑「{self.object.name}」",
                "cancel_url": reverse(
                    "core:class_members",
                    kwargs={"serial": self.object.serial},
                ),
            }
        )
        return context

    def get_success_url(self):
        return reverse(
            "core:class_members",
            kwargs={"serial": self.object.serial},
        )

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "班级信息已更新。")
        return response


class ClassroomMembersView(AdminRequiredMixin, View):
    template_name = "management/class_members.html"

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

        return {
            "classroom": classroom,
            "teachers": teachers,
            "students": students,
            "teacher_form": teacher_form,
            "student_form": student_form,
            "teacher_available": teacher_form.fields["members"].queryset.count(),
            "student_available": student_form.fields["members"].queryset.count(),
            "page_title": f"{classroom.name} · 班级成员",
            "audience": "admin",
            "role_label": ROLE_LABEL["admin"],
            "active_nav": "classes",
        }

    def get(self, request, serial):
        classroom = get_object_or_404(Classroom, serial=serial)
        return render(request, self.template_name, self._context(classroom))

    def post(self, request, serial):
        classroom = get_object_or_404(Classroom, serial=serial)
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
