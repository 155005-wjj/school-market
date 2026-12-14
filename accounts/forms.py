import re

from django import forms
from django.contrib.auth import authenticate, password_validation
from django.core.exceptions import ValidationError

from accounts.models import User


def normalize_student_no(value):
    return (value or "").strip()


def validate_student_no(value):
    if not re.fullmatch(r"[A-Za-z0-9_-]{4,20}", value or ""):
        raise ValidationError("学号须为 4—20 位字母、数字、下划线或短横线")
    if User.objects.filter(username__iexact=value).exists():
        raise ValidationError("该学号已注册")
    return value


def validate_phone(value):
    if not re.fullmatch(r"1\d{10}", value or ""):
        raise ValidationError("请输入 11 位中国大陆手机号")
    return value


def validate_password_strength(value):
    if len(value or "") < 10 or len(value) > 128:
        raise ValidationError("密码长度须为 10—128 位")
    if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        raise ValidationError("密码须同时包含字母和数字")
    try:
        password_validation.validate_password(value)
    except ValidationError as error:
        raise ValidationError(error.messages) from None
    return value


class RegisterForm(forms.Form):
    student_no = forms.CharField(
        label="学号", max_length=20,
        widget=forms.TextInput(attrs={"placeholder": "4—20 位字母、数字或短横线", "autocomplete": "username"}),
    )
    name = forms.CharField(
        label="姓名", max_length=20,
        widget=forms.TextInput(attrs={"placeholder": "用于平台展示的姓名", "autocomplete": "name"}),
    )
    phone = forms.CharField(
        label="手机号", max_length=11,
        widget=forms.TextInput(attrs={"placeholder": "11 位手机号", "autocomplete": "tel"}),
    )
    password = forms.CharField(
        label="密码", strip=False,
        widget=forms.PasswordInput(attrs={"placeholder": "至少 10 位，包含字母和数字", "autocomplete": "new-password"}),
    )
    password_confirm = forms.CharField(
        label="确认密码", strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean_student_no(self):
        return validate_student_no(normalize_student_no(self.cleaned_data["student_no"]))

    def clean_phone(self):
        return validate_phone(self.cleaned_data["phone"].strip())

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not name:
            raise ValidationError("姓名不能为空")
        return name

    def clean_password(self):
        return validate_password_strength(self.cleaned_data["password"])

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get("password")
        confirm = cleaned.get("password_confirm")
        if password and confirm and password != confirm:
            self.add_error("password_confirm", "两次输入的密码不一致")
        return cleaned


class LoginForm(forms.Form):
    student_no = forms.CharField(
        label="学号", max_length=20,
        widget=forms.TextInput(attrs={"placeholder": "请输入学号", "autocomplete": "username"}),
    )
    password = forms.CharField(
        label="密码", strip=False,
        widget=forms.PasswordInput(attrs={"placeholder": "请输入密码", "autocomplete": "current-password"}),
    )

    def clean(self):
        cleaned = super().clean()
        student_no = (cleaned.get("student_no") or "").strip()
        password = cleaned.get("password")
        if student_no and password:
            user = authenticate(self.request, username=student_no, password=password)
            if user is None:
                raise ValidationError("学号或密码错误")
            cleaned["user"] = user
        return cleaned

    def __init__(self, *args, request=None, **kwargs):
        self.request = request
        super().__init__(*args, **kwargs)
