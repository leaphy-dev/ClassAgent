from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.shortcuts import redirect


class AdminRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Only administrators may use management pages."""

    def test_func(self):
        user = self.request.user
        return user.is_authenticated and user.is_active and user.is_admin

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            messages.error(self.request, "需要管理员权限。")
            return redirect("core:dashboard")
        return super().handle_no_permission()
