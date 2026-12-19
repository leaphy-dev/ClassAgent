from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError
from django.db.models import Q

from classroom.models import Assignment, Classroom
from user.models.enum import UserRole

User = get_user_model()

ROLE_CHOICES = [
    (UserRole.ADMIN, "管理员"),
    (UserRole.TEACHER, "教师"),
    (UserRole.STUDENT, "学生"),
    (UserRole.GUEST, "访客"),
]


class StyledFormMixin:
    """Give every widget the management page CSS class."""

    def _style_widgets(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", "checkbox")
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                widget.attrs.setdefault("class", "select")
            else:
                widget.attrs.setdefault("class", "input")


class ClassroomForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Classroom
        fields = ("name", "subject", "term")
        labels = {
            "name": "班级名称",
            "subject": "科目",
            "term": "学期",
        }
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "例如：高等数学 A 班"}),
            "subject": forms.TextInput(attrs={"placeholder": "例如：数学"}),
            "term": forms.TextInput(attrs={"placeholder": "例如：2026-秋"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["name"].help_text = ""
        self._style_widgets()


class AssignmentForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Assignment
        fields = (
            "title",
            "content",
            "question_type",
            "allow_edit_after_submit",
            "full_score",
        )
        labels = {
            "title": "作业标题",
            "content": "题目内容",
            "question_type": "题型",
            "allow_edit_after_submit": "允许提交后修改",
            "full_score": "满分",
        }
        help_texts = {
            "allow_edit_after_submit": "勾选后学生可以在提交后、批改前修改答案。",
            "full_score": "用于 AI 辅助批改时的分数建议范围，必须大于 0。",
        }
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "例如：第一章课后练习"}),
            "content": forms.Textarea(attrs={"rows": 5}),
            "full_score": forms.NumberInput(
                attrs={"step": "0.01", "min": "0.01", "placeholder": "例如：100"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["question_type"].choices = Assignment.QuestionType.choices
        self.fields["question_type"].initial = Assignment.QuestionType.SHORT_ANSWER
        self._style_widgets()


class UserCreateForm(StyledFormMixin, forms.ModelForm):
    password1 = forms.CharField(
        label="初始密码",
        strip=False,
        help_text="至少 8 位，不能是常见密码。",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label="确认密码",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    class Meta:
        model = User
        fields = ("user_id", "email", "last_name", "first_name", "role", "is_active")
        labels = {
            "user_id": "账号 ID",
            "email": "邮箱",
            "last_name": "姓氏",
            "first_name": "名字",
            "role": "角色",
            "is_active": "启用账号",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["user_id"].required = True
        self.fields["email"].required = False
        self.fields["role"].choices = ROLE_CHOICES
        self.fields["is_active"].help_text = "取消勾选后，账号将无法登录。"
        if self.instance.pk is None:
            self.fields["role"].initial = UserRole.STUDENT
            self.fields["is_active"].initial = True
        self._style_widgets()

    def clean_user_id(self):
        user_id = (self.cleaned_data.get("user_id") or "").strip()
        if not user_id:
            raise ValidationError("账号 ID 不能为空。")
        if User.objects.filter(
            Q(user_id=user_id) | Q(username=user_id)
        ).exists():
            raise ValidationError("这个账号 ID 已被使用。")
        return user_id

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")

        if password1 or password2:
            if password1 != password2:
                self.add_error("password2", "两次输入的密码不一致。")
            elif password1:
                try:
                    password_validation.validate_password(password1)
                except ValidationError as exc:
                    self.add_error("password1", exc)
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = user.user_id
        user.email = user.email or ""
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class UserUpdateForm(StyledFormMixin, forms.ModelForm):
    new_password1 = forms.CharField(
        label="新密码",
        required=False,
        strip=False,
        help_text="留空表示不修改密码。",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    new_password2 = forms.CharField(
        label="确认新密码",
        required=False,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    class Meta:
        model = User
        fields = ("email", "last_name", "first_name", "role", "is_active")
        labels = {
            "email": "邮箱",
            "last_name": "姓氏",
            "first_name": "名字",
            "role": "角色",
            "is_active": "启用账号",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].required = False
        self.fields["role"].choices = ROLE_CHOICES
        self.fields["is_active"].help_text = "取消勾选后，账号将无法登录。"
        self._style_widgets()

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("new_password1")
        password2 = cleaned.get("new_password2")

        if password1 or password2:
            if password1 != password2:
                self.add_error("new_password2", "两次输入的密码不一致。")
            elif password1:
                try:
                    password_validation.validate_password(password1, self.instance)
                except ValidationError as exc:
                    self.add_error("new_password1", exc)
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = user.email or ""
        if self.cleaned_data.get("new_password1"):
            user.set_password(self.cleaned_data["new_password1"])
        if commit:
            user.save()
        return user


class ProfileForm(StyledFormMixin, forms.ModelForm):
    new_password1 = forms.CharField(
        label="新密码",
        required=False,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    new_password2 = forms.CharField(
        label="确认新密码",
        required=False,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    class Meta:
        model = User
        fields = (
            "email",
            "last_name",
            "first_name",
            "email_notifications_enabled",
        )
        labels = {
            "email": "邮箱",
            "last_name": "姓氏",
            "first_name": "名字",
            "email_notifications_enabled": "作业邮件通知",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].required = False
        self._style_widgets()

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = user.email or ""
        if self.cleaned_data.get("new_password1"):
            user.set_password(self.cleaned_data["new_password1"])
        if commit:
            user.save()
        return user


class RuntimeSettingForm(StyledFormMixin, forms.Form):
    enabled = forms.BooleanField(
        label="启用智能体",
        required=False,
    )
    chatflow_api_base = forms.CharField(
        label="Chatflow API 地址",
        required=False,
        help_text="例如：https://api.dify.ai/v1",
        widget=forms.TextInput(attrs={"placeholder": "https://api.dify.ai/v1"}),
    )
    chatflow_api_key = forms.CharField(
        label="Chatflow API Key",
        required=False,
        strip=False,
        help_text="留空表示不修改。",
        widget=forms.PasswordInput(
            attrs={"autocomplete": "off", "placeholder": "留空表示不修改"}
        ),
    )
    workflow_assignment_generate_api_base = forms.CharField(
        label="AI 出题工作流 API 地址",
        required=False,
        help_text="留空时使用上方 Chatflow API 地址。",
        widget=forms.TextInput(
            attrs={"placeholder": "留空时使用 Chatflow API 地址"}
        ),
    )
    workflow_assignment_generate_api_key = forms.CharField(
        label="AI 出题工作流 API Key",
        required=False,
        strip=False,
        help_text="留空表示不修改。",
        widget=forms.PasswordInput(
            attrs={"autocomplete": "off", "placeholder": "留空表示不修改"}
        ),
    )
    workflow_assignment_grade_api_base = forms.CharField(
        label="AI 批改工作流 API 地址",
        required=False,
        help_text="留空时使用上方 Chatflow API 地址。",
        widget=forms.TextInput(
            attrs={"placeholder": "留空时使用 Chatflow API 地址"}
        ),
    )
    workflow_assignment_grade_api_key = forms.CharField(
        label="AI 批改工作流 API Key",
        required=False,
        strip=False,
        help_text="用于 AI 辅助作业批改，留空表示不修改。",
        widget=forms.PasswordInput(
            attrs={"autocomplete": "off", "placeholder": "留空表示不修改"}
        ),
    )
    welcome_text = forms.CharField(
        label="助手欢迎语",
        required=False,
        help_text="显示在智能体欢迎区域。",
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    email_enabled = forms.BooleanField(
        label="启用邮件发送",
        required=False,
        help_text="关闭后不通过邮箱服务器发送邮件。",
    )
    email_host = forms.CharField(
        label="SMTP 服务器",
        required=False,
        help_text="例如：smtp.example.com",
        widget=forms.TextInput(attrs={"placeholder": "smtp.example.com"}),
    )
    email_port = forms.CharField(
        label="SMTP 端口",
        required=False,
        help_text="常用端口：587（STARTTLS）或 465（SSL）。",
        widget=forms.TextInput(attrs={"placeholder": "587", "inputmode": "numeric"}),
    )
    email_username = forms.CharField(
        label="邮箱账号",
        required=False,
        help_text="SMTP 登录账号。",
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )
    email_password = forms.CharField(
        label="邮箱密码 / 授权码",
        required=False,
        strip=False,
        help_text="留空表示不修改。",
        widget=forms.PasswordInput(
            attrs={"autocomplete": "off", "placeholder": "留空表示不修改"}
        ),
    )
    email_use_tls = forms.BooleanField(
        label="启用 TLS",
        required=False,
        help_text="使用 STARTTLS 加密连接。",
    )
    email_from_email = forms.CharField(
        label="发件人地址",
        required=False,
        help_text="例如：ClassAgent <noreply@example.com>",
        widget=forms.TextInput(attrs={"placeholder": "noreply@example.com"}),
    )
    site_base_url = forms.CharField(
        label="部署地址",
        required=False,
        help_text="用于生成邮件跳转链接，留空时使用当前请求地址。",
        widget=forms.TextInput(
            attrs={
                "placeholder": "例如：https://classagent.kei.ink:9443",
                "inputmode": "url",
            }
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_widgets()

    def clean_site_base_url(self):
        value = (self.cleaned_data.get("site_base_url") or "").strip()
        value = value.rstrip("/")
        if value and not (
            value.startswith("http://") or value.startswith("https://")
        ):
            raise ValidationError(
                "部署地址必须以 http:// 或 https:// 开头。"
            )
        return value

    def clean_email_port(self):
        port = (self.cleaned_data.get("email_port") or "").strip()
        if not port:
            return "587"
        if not port.isdigit() or not (1 <= int(port) <= 65535):
            raise ValidationError("端口必须是 1 到 65535 之间的数字。")
        return port


class SubmissionAnswerForm(StyledFormMixin, forms.Form):
    answer = forms.CharField(
        label="我的答案",
        widget=forms.Textarea(
            attrs={"rows": 6, "placeholder": "请在这里填写你的答案。"}
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_widgets()


class GradeSubmissionForm(StyledFormMixin, forms.Form):
    score = forms.DecimalField(
        label="得分",
        max_digits=5,
        decimal_places=2,
        min_value=0,
        widget=forms.NumberInput(attrs={"step": "0.01", "placeholder": "得分"}),
    )
    feedback = forms.CharField(
        label="评语",
        required=False,
        widget=forms.Textarea(
            attrs={"rows": 2, "placeholder": "可选，填写批改评语"}
        ),
    )

    def __init__(self, *args, max_score=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.max_score = max_score
        if max_score is not None:
            self.fields["score"].widget.attrs["max"] = str(max_score)
            self.fields["score"].help_text = f"作业满分：{max_score}"
        self._style_widgets()

    def clean_score(self):
        score = self.cleaned_data.get("score")
        if (
            score is not None
            and self.max_score is not None
            and score > self.max_score
        ):
            raise ValidationError(
                f"得分不能超过作业满分（{self.max_score}）。"
            )
        return score


class ReturnSubmissionForm(StyledFormMixin, forms.Form):
    reason = forms.CharField(
        label="打回原因",
        widget=forms.Textarea(
            attrs={"rows": 3, "placeholder": "请填写需要学生修改的原因。"}
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_widgets()


class SettingsImportForm(StyledFormMixin, forms.Form):
    file = forms.FileField(
        label="配置文件",
        help_text="选择导出的 JSON 配置文件。",
        widget=forms.FileInput(
            attrs={"accept": ".json,application/json"}
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_widgets()


class TestEmailForm(StyledFormMixin, forms.Form):
    to_email = forms.EmailField(
        label="收件人邮箱",
        help_text="使用已保存的邮箱服务器配置发送一封测试邮件。",
        error_messages={"invalid": "请输入有效的邮箱地址。"},
        widget=forms.EmailInput(
            attrs={"placeholder": "you@example.com", "autocomplete": "off"}
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_widgets()


class MemberAddForm(StyledFormMixin, forms.Form):
    members = forms.ModelMultipleChoiceField(
        queryset=User.objects.none(),
        required=True,
        label="选择成员",
        help_text="按住 Ctrl 可多选。",
        error_messages={"required": "请选择至少一位成员。"},
        widget=forms.SelectMultiple(attrs={"size": 8}),
    )

    def __init__(self, *args, role, exclude_ids=None, **kwargs):
        super().__init__(*args, **kwargs)

        queryset = User.objects.filter(
            role=role,
            is_active=True,
            is_superuser=False,
        ).order_by("user_id")

        if exclude_ids:
            queryset = queryset.exclude(pk__in=exclude_ids)

        self.fields["members"].queryset = queryset
        self.fields["members"].label = (
            "选择教师" if role == UserRole.TEACHER else "选择学生"
        )
        self._style_widgets()
        self.fields["members"].widget.attrs.update(
            {"class": "select select--multi", "size": 8}
        )
