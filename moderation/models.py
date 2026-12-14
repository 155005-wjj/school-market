from django.db import models

from accounts.models import User
from core.constants import REPORT_TYPES


class Report(models.Model):
    class TargetType(models.TextChoices):
        ITEM = "item", "招领信息"
        PRODUCT = "product", "商品"
        ORDER = "order", "订单"

    class Status(models.TextChoices):
        SUBMITTED = "submitted", "待受理"
        REVIEWING = "reviewing", "处理中"
        RESOLVED = "resolved", "已处置"
        REJECTED = "rejected", "已驳回"

    reporter = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reports",
                                 verbose_name="举报人")
    target_type = models.CharField("对象类型", max_length=10, choices=TargetType.choices)
    target_id = models.PositiveIntegerField("对象编号")
    report_type = models.CharField("举报类型", max_length=20,
                                   choices=[(value, value) for value in REPORT_TYPES])
    description = models.CharField("举报说明", max_length=500)
    status = models.CharField("状态", max_length=12, choices=Status.choices,
                              default=Status.SUBMITTED)
    result = models.CharField("处理结果", max_length=500, blank=True)
    handled_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="handled_reports", verbose_name="处理人")
    handled_at = models.DateTimeField("处理时间", null=True, blank=True)
    created_at = models.DateTimeField("举报时间", auto_now_add=True)

    class Meta:
        verbose_name = "举报"
        verbose_name_plural = "举报"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "target_type"])]

    def __str__(self):
        return f"举报#{self.pk} {self.get_target_type_display()} {self.target_id}"


class ModerationAction(models.Model):
    report = models.ForeignKey(Report, on_delete=models.SET_NULL, null=True, blank=True,
                               related_name="actions", verbose_name="关联举报")
    target_type = models.CharField("对象类型", max_length=20)
    target_id = models.PositiveIntegerField("对象编号")
    operator = models.ForeignKey(User, on_delete=models.CASCADE,
                                 related_name="moderation_actions", verbose_name="操作人")
    action = models.CharField("处置动作", max_length=20)
    reason = models.CharField("处置原因", max_length=500, blank=True)
    before_status = models.CharField("原状态", max_length=20, blank=True)
    after_status = models.CharField("新状态", max_length=20, blank=True)
    created_at = models.DateTimeField("处置时间", auto_now_add=True)

    class Meta:
        verbose_name = "治理记录"
        verbose_name_plural = "治理记录"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.target_type}#{self.target_id} {self.action}"
