import json

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views import View

from ..forms import RuntimeSettingForm, SettingsImportForm, TestEmailForm
from ..permissions import AdminRequiredMixin
from ..services import EmailService, RuntimeSettingService
from ..settings_registry import SETTINGS
from .utils import ROLE_LABEL


class SettingsView(AdminRequiredMixin, View):
    template_name = "management/settings.html"

    @staticmethod
    def _initial():
        return {
            "enabled": RuntimeSettingService().get("dify.enabled"),
            "chatflow_api_base": RuntimeSettingService().get(
                "dify.chatflow.api_base"
            ),
            "workflow_assignment_generate_api_base": RuntimeSettingService().get(
                "dify.workflow.assignment_generate.api_base"
            ),
            "workflow_assignment_grade_api_base": RuntimeSettingService().get(
                "dify.workflow.assignment_grade.api_base"
            ),
            "welcome_text": RuntimeSettingService().get("assistant.welcome_text"),
            "email_enabled": RuntimeSettingService().get("email.enabled"),
            "email_host": RuntimeSettingService().get("email.host"),
            "email_port": RuntimeSettingService().get("email.port"),
            "email_username": RuntimeSettingService().get("email.username"),
            "email_use_tls": RuntimeSettingService().get("email.use_tls"),
            "email_from_email": RuntimeSettingService().get("email.from_email"),
            "site_base_url": RuntimeSettingService().get("site.base_url"),
        }

    @staticmethod
    def _context(form, test_form=None, import_form=None):
        configured = bool(
            RuntimeSettingService().get("dify.chatflow.api_key")
        )
        form.fields["chatflow_api_key"].help_text = (
            "已配置，留空表示不修改。"
            if configured
            else "尚未配置，可留空使用环境变量。"
        )
        workflow_key_configured = bool(
            RuntimeSettingService().get(
                "dify.workflow.assignment_generate.api_key"
            )
        )
        form.fields["workflow_assignment_generate_api_key"].help_text = (
            "已配置，留空表示不修改。"
            if workflow_key_configured
            else "尚未配置 AI 出题工作流 API Key。"
        )
        grade_workflow_key_configured = bool(
            RuntimeSettingService().get(
                "dify.workflow.assignment_grade.api_key"
            )
        )
        form.fields["workflow_assignment_grade_api_key"].help_text = (
            "已配置，留空表示不修改。"
            if grade_workflow_key_configured
            else "尚未配置 AI 批改工作流 API Key。"
        )
        email_password_configured = bool(
            RuntimeSettingService().get("email.password")
        )
        form.fields["email_password"].help_text = (
            "已配置，留空表示不修改。"
            if email_password_configured
            else "尚未配置。"
        )
        return {
            "form": form,
            "test_form": test_form or TestEmailForm(),
            "import_form": import_form or SettingsImportForm(),
            "api_key_configured": configured,
            "email_password_configured": email_password_configured,
            "page_title": "系统设置 · ClassAgent",
            "audience": "admin",
            "role_label": ROLE_LABEL["admin"],
            "active_nav": "settings",
        }

    def get(self, request):
        form = RuntimeSettingForm(initial=self._initial())
        return render(request, self.template_name, self._context(form))

    def post(self, request):
        if request.POST.get("action") == "send_test_email":
            test_form = TestEmailForm(request.POST)
            if not test_form.is_valid():
                form = RuntimeSettingForm(initial=self._initial())
                return render(
                    request,
                    self.template_name,
                    self._context(form, test_form=test_form),
                )

            to_email = test_form.cleaned_data["to_email"]
            try:
                EmailService.send_test(to_email)
            except Exception as exc:
                messages.error(request, f"测试邮件发送失败：{exc}")
            else:
                messages.success(request, f"测试邮件已发送至 {to_email}。")
            return redirect("core:settings")

        form = RuntimeSettingForm(request.POST)

        if not form.is_valid():
            return render(request, self.template_name, self._context(form))

        data = form.cleaned_data

        RuntimeSettingService().set(
            "dify.enabled",
            data["enabled"],
            actor=request.user,
        )
        RuntimeSettingService().set(
            "dify.chatflow.api_base",
            data["chatflow_api_base"],
            actor=request.user,
        )
        if data["chatflow_api_key"]:
            RuntimeSettingService().set(
                "dify.chatflow.api_key",
                data["chatflow_api_key"],
                actor=request.user,
            )
        RuntimeSettingService().set(
            "dify.workflow.assignment_generate.api_base",
            data["workflow_assignment_generate_api_base"],
            actor=request.user,
        )
        if data["workflow_assignment_generate_api_key"]:
            RuntimeSettingService().set(
                "dify.workflow.assignment_generate.api_key",
                data["workflow_assignment_generate_api_key"],
                actor=request.user,
            )
        RuntimeSettingService().set(
            "dify.workflow.assignment_grade.api_base",
            data["workflow_assignment_grade_api_base"],
            actor=request.user,
        )
        if data["workflow_assignment_grade_api_key"]:
            RuntimeSettingService().set(
                "dify.workflow.assignment_grade.api_key",
                data["workflow_assignment_grade_api_key"],
                actor=request.user,
            )
        RuntimeSettingService().set(
            "assistant.welcome_text",
            data["welcome_text"],
            actor=request.user,
        )
        RuntimeSettingService().set(
            "email.enabled",
            data["email_enabled"],
            actor=request.user,
        )
        RuntimeSettingService().set(
            "email.host",
            data["email_host"],
            actor=request.user,
        )
        RuntimeSettingService().set(
            "email.port",
            data["email_port"],
            actor=request.user,
        )
        RuntimeSettingService().set(
            "email.username",
            data["email_username"],
            actor=request.user,
        )
        if data["email_password"]:
            RuntimeSettingService().set(
                "email.password",
                data["email_password"],
                actor=request.user,
            )
        RuntimeSettingService().set(
            "email.use_tls",
            data["email_use_tls"],
            actor=request.user,
        )
        RuntimeSettingService().set(
            "email.from_email",
            data["email_from_email"],
            actor=request.user,
        )
        RuntimeSettingService().set(
            "site.base_url",
            data["site_base_url"],
            actor=request.user,
        )

        messages.success(request, "系统设置已保存。")
        return redirect("core:settings")


class SettingsExportView(AdminRequiredMixin, View):
    def get(self, request):
        payload = {
            "version": 1,
            "exported_at": timezone.now().isoformat(),
            "settings": RuntimeSettingService().all(),
        }
        response = HttpResponse(
            json.dumps(payload, ensure_ascii=False, indent=2),
            content_type="application/json; charset=utf-8",
        )
        response["Content-Disposition"] = (
            'attachment; filename="classagent-settings.json"'
        )
        return response


class SettingsImportView(AdminRequiredMixin, View):
    def get(self, request):
        return redirect("core:settings")

    def post(self, request):
        form = SettingsImportForm(request.POST, request.FILES)
        if not form.is_valid():
            messages.error(request, "请选择有效的 JSON 配置文件。")
            return redirect("core:settings")

        uploaded = form.cleaned_data["file"]
        if uploaded.size > 1024 * 1024:
            messages.error(request, "配置文件不能超过 1MB。")
            return redirect("core:settings")

        try:
            payload = json.loads(uploaded.read().decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            messages.error(request, "配置文件不是有效的 JSON。")
            return redirect("core:settings")

        settings_data = payload.get("settings") if isinstance(payload, dict) else None
        if not isinstance(settings_data, dict):
            messages.error(request, "配置文件缺少 settings 配置项。")
            return redirect("core:settings")

        applied = 0
        skipped = []
        for key, value in settings_data.items():
            if key not in SETTINGS:
                skipped.append(key)
                continue
            RuntimeSettingService().set(key, value, actor=request.user)
            applied += 1

        if applied == 0:
            messages.error(request, "配置文件中没有可导入的设置项。")
            return redirect("core:settings")

        message = f"已导入 {applied} 项配置。"
        if skipped:
            message += f"已忽略 {len(skipped)} 项未知配置。"
        messages.success(request, message)
        return redirect("core:settings")
