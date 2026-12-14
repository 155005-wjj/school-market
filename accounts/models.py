from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        USER = "user", "普通用户"
        ADMIN = "admin", "管理员"

    class Status(models.TextChoices):
        ACTIVE = "active", "正常"
        RESTRICTED = "restricted", "限制发布"
        BANNED = "banned", "已封禁"

    name = models.CharField("姓名", max_length=20)
    phone = models.CharField("手机号", max_length=11)
    role = models.CharField("角色", max_length=10, choices=Role.choices, default=Role.USER)
    status = models.CharField("账号状态", max_length=12, choices=Status.choices, default=Status.ACTIVE)
    last_seen = models.DateTimeField("最近活动", null=True, blank=True)

    REQUIRED_FIELDS = ["name", "phone"]

    class Meta:
        verbose_name = "用户"
        verbose_name_plural = "用户"
        ordering = ["-date_joined"]

    def __str__(self):
        return f"{self.name}（{self.username}）"

    @property
    def student_no(self):
        return self.username

    @property
    def is_admin(self):
        return self.role == self.Role.ADMIN

    @property
    def can_publish(self):
        return self.status == self.Status.ACTIVE

    def get_full_name(self):
        return self.name or self.username

    def get_short_name(self):
        return self.name or self.username


class Notification(models.Model):
    class Status(models.TextChoices):
        UNREAD = "unread", "未读"
        READ = "read", "已读"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications",
                             verbose_name="接收人")
    content = models.CharField("通知内容", max_length=200)
    link = models.CharField("站内链接", max_length=200, blank=True)
    status = models.CharField("状态", max_length=10, choices=Status.choices, default=Status.UNREAD)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        verbose_name = "站内通知"
        verbose_name_plural = "站内通知"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.name}: {self.content}"


def notify(user, content, link=""):
    if user is None:
        return None
    return Notification.objects.create(user=user, content=content[:200], link=link[:200])
