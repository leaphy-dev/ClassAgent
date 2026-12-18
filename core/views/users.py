from django.contrib import messages
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, ListView, UpdateView

from user.models import User
from user.models.enum import UserRole

from ..forms import ROLE_CHOICES, UserCreateForm, UserUpdateForm
from ..permissions import AdminRequiredMixin
from .mixins import ManagementContextMixin
from .utils import ROLE_LABEL


class UserListView(AdminRequiredMixin, ManagementContextMixin, ListView):
    model = User
    template_name = "management/users.html"
    context_object_name = "users"
    paginate_by = 20
    active_nav = "users"

    def get_queryset(self):
        queryset = User.objects.all().order_by("user_id")

        keyword = (self.request.GET.get("q") or "").strip()
        role = (self.request.GET.get("role") or "").strip().upper()
        status = (self.request.GET.get("status") or "").strip()

        if keyword:
            queryset = queryset.filter(
                Q(user_id__icontains=keyword)
                | Q(username__icontains=keyword)
                | Q(email__icontains=keyword)
                | Q(first_name__icontains=keyword)
                | Q(last_name__icontains=keyword)
            )

        if role in UserRole.values:
            queryset = queryset.filter(role=role)

        if status == "active":
            queryset = queryset.filter(is_active=True)
        elif status == "inactive":
            queryset = queryset.filter(is_active=False)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "page_title": "用户管理 · ClassAgent",
                "q": (self.request.GET.get("q") or "").strip(),
                "role": (self.request.GET.get("role") or "").strip().upper(),
                "status": (self.request.GET.get("status") or "").strip(),
                "role_choices": ROLE_CHOICES,
            }
        )
        return context


class UserCreateView(AdminRequiredMixin, ManagementContextMixin, CreateView):
    model = User
    form_class = UserCreateForm
    template_name = "management/user_form.html"
    active_nav = "users"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "page_title": "新建用户 · ClassAgent",
                "form_title": "新建用户",
                "is_create": True,
                "cancel_url": reverse("core:users"),
            }
        )
        return context

    def form_valid(self, form):
        user = form.save()
        messages.success(
            self.request,
            f"用户「{user.display_name() or user.user_id}」已创建。",
        )
        return redirect("core:users")


class UserUpdateView(AdminRequiredMixin, ManagementContextMixin, UpdateView):
    model = User
    form_class = UserUpdateForm
    template_name = "management/user_form.html"
    context_object_name = "managed_user"
    active_nav = "users"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "page_title": f"编辑 {self.object.user_id} · ClassAgent",
                "form_title": f"编辑「{self.object.display_name() or self.object.user_id}」",
                "is_create": False,
                "cancel_url": reverse("core:users"),
            }
        )
        return context

    def form_valid(self, form):
        target = self.object
        new_role = form.cleaned_data["role"]
        new_active = form.cleaned_data["is_active"]

        if target == self.request.user:
            if new_role != target.role:
                form.add_error("role", "不能修改自己的角色。")
            if not new_active:
                form.add_error("is_active", "不能停用自己。")
            if form.errors:
                return self.form_invalid(form)

        loses_admin = target.is_admin and (
            not new_active
            or (not target.is_superuser and new_role != UserRole.ADMIN)
        )

        if loses_admin:
            has_other_admin = (
                User.objects
                .filter(
                    Q(role=UserRole.ADMIN) | Q(is_superuser=True),
                    is_active=True,
                )
                .exclude(pk=target.pk)
                .exists()
            )

            if not has_other_admin:
                if not new_active:
                    form.add_error(
                        "is_active",
                        "至少需要保留一个启用中的管理员。",
                    )
                else:
                    form.add_error(
                        "role",
                        "至少需要保留一个管理员。",
                    )
                return self.form_invalid(form)

        response = super().form_valid(form)
        messages.success(self.request, "用户信息已更新。")
        return response

    def get_success_url(self):
        return reverse("core:users")


class UserDeleteView(AdminRequiredMixin, View):
    template_name = "management/user_delete.html"

    @staticmethod
    def _delete_block_reason(request, target):
        if target.pk == request.user.pk:
            return "不能删除当前登录账号。"

        created_count = target.created_classrooms.count()
        if created_count:
            return (
                f"该用户创建了 {created_count} 个班级，"
                "请先转移或删除这些班级后再删除用户。"
            )

        created_assignment_count = target.created_assignments.count()
        if created_assignment_count:
            return (
                f"该用户创建了 {created_assignment_count} 份作业，"
                "请先转移或删除这些作业后再删除用户。"
            )

        if target.is_admin:
            has_other_admin = (
                User.objects
                .filter(
                    Q(role=UserRole.ADMIN) | Q(is_superuser=True),
                    is_active=True,
                )
                .exclude(pk=target.pk)
                .exists()
            )
            if not has_other_admin:
                return "系统至少需要保留一个启用中的管理员。"

        return None

    def get(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        block_reason = self._delete_block_reason(request, target)

        context = {
            "target_user": target,
            "block_reason": block_reason,
            "can_delete": block_reason is None,
            "related_counts": {
                "created_classrooms": target.created_classrooms.count(),
                "enrollments": target.enrollments.count(),
                "teachings": target.teachings.count(),
                "conversations": target.conversations.count(),
                "api_keys": target.api_keys.count(),
            },
            "created_classrooms": target.created_classrooms.all()[:10],
            "page_title": f"删除用户 {target.user_id or target.pk} · ClassAgent",
            "audience": "admin",
            "role_label": ROLE_LABEL["admin"],
            "active_nav": "users",
        }
        return render(request, self.template_name, context)

    def post(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        block_reason = self._delete_block_reason(request, target)

        if block_reason:
            messages.error(request, block_reason)
            return redirect("core:user_delete", pk=target.pk)

        if request.POST.get("confirm") != "yes":
            messages.error(request, "请勾选确认删除。")
            return redirect("core:user_delete", pk=target.pk)

        user_id = target.user_id or str(target.pk)

        try:
            target.delete()
        except ProtectedError:
            messages.error(request, "该用户仍有关联数据，无法删除。")
            return redirect("core:user_delete", pk=target.pk)

        messages.success(request, f"用户「{user_id}」已删除。")
        return redirect("core:users")
