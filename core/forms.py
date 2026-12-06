from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError
from django.db.models import Q

from classroom.models import Classroom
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
        fields = ("email", "last_name", "first_name")
        labels = {
            "email": "邮箱",
            "last_name": "姓氏",
            "first_name": "名字",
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
