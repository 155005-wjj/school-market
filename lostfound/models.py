from django.db import models
from django.db.models import Q

from accounts.models import User
from core.constants import CAMPUSES, ITEM_CATEGORIES


def item_category_choices():
    return [(value, value) for value in ITEM_CATEGORIES]


class Item(models.Model):
    class Kind(models.TextChoices):
        LOST = "lost", "丢失物品"
        FOUND = "found", "拾取物品"

    class Status(models.TextChoices):
        SEARCHING = "searching", "寻人中"
        WAITING = "waiting", "待认领"
        REVIEWING = "reviewing", "待审核"
        CLAIMED = "claimed", "已认领"
        FOUND = "found", "已找回"
        CLOSED = "closed", "已关闭"

    class Review(models.TextChoices):
        PENDING = "pending", "待审核"
        APPROVED = "approved", "已通过"
        REJECTED = "rejected", "已驳回"

    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="items",
                              verbose_name="发布人")
    kind = models.CharField("信息类型", max_length=10, choices=Kind.choices)
    title = models.CharField("物品名称", max_length=60)
    category = models.CharField("物品类别", max_length=20, choices=item_category_choices())
    event_time = models.DateTimeField("遗失或拾取时间")
    campus = models.CharField("校区", max_length=20, choices=[(c, c) for c in CAMPUSES])
    building = models.CharField("楼栋", max_length=40)
    floor = models.CharField("楼层", max_length=20)
    location_detail = models.CharField("详细地点", max_length=100)
    description = models.TextField("特征描述", max_length=800)
    brand_model = models.CharField("品牌型号", max_length=60, blank=True)
    color = models.CharField("颜色", max_length=30, blank=True)
    contact_name = models.CharField("联系人", max_length=20)
    contact = models.CharField("联系方式", max_length=40)
    storage_location = models.CharField("暂存位置", max_length=100, blank=True)
    status = models.CharField("状态", max_length=20, choices=Status.choices)
    review_status = models.CharField("审核状态", max_length=10, choices=Review.choices,
                                     default=Review.PENDING)
    review_reason = models.CharField("审核意见", max_length=500, blank=True)
    created_at = models.DateTimeField("发布时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        verbose_name = "招领信息"
        verbose_name_plural = "招领信息"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["review_status", "category", "campus", "created_at"]),
        ]

    def __str__(self):
        return self.title

    @property
    def is_lost(self):
        return self.kind == self.Kind.LOST

    @property
    def initial_status(self):
        return self.Status.SEARCHING if self.is_lost else self.Status.WAITING


class ItemImage(models.Model):
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="images",
                             verbose_name="招领信息")
    image = models.ImageField("图片", upload_to="items/%Y/%m")
    created_at = models.DateTimeField("上传时间", auto_now_add=True)

    class Meta:
        verbose_name = "招领图片"
        verbose_name_plural = "招领图片"

    def __str__(self):
        return f"{self.item.title} 的图片"


class Claim(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "待处理"
        APPROVED = "approved", "已通过"
        REJECTED = "rejected", "已拒绝"

    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="claims",
                             verbose_name="招领信息")
    applicant = models.ForeignKey(User, on_delete=models.CASCADE, related_name="claims",
                                  verbose_name="认领人")
    evidence = models.TextField("归属佐证", max_length=500)
    status = models.CharField("状态", max_length=10, choices=Status.choices,
                              default=Status.PENDING)
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="reviewed_claims", verbose_name="审批人")
    reviewed_at = models.DateTimeField("审批时间", null=True, blank=True)
    handover_note = models.CharField("交接说明", max_length=500, blank=True)
    handover_at = models.DateTimeField("交接时间", null=True, blank=True)
    created_at = models.DateTimeField("申请时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        verbose_name = "认领申请"
        verbose_name_plural = "认领申请"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["item"],
                condition=Q(status="pending"),
                name="one_pending_claim_per_item",
            ),
        ]

    def __str__(self):
        return f"{self.item.title} - {self.applicant.name}"


class ItemEvent(models.Model):
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="events",
                             verbose_name="招领信息")
    claim = models.ForeignKey(Claim, on_delete=models.SET_NULL, null=True, blank=True,
                              related_name="events", verbose_name="认领申请")
    operator = models.ForeignKey(User, on_delete=models.CASCADE, related_name="item_events",
                                 verbose_name="操作人")
    from_status = models.CharField("原状态", max_length=20, blank=True)
    to_status = models.CharField("新状态", max_length=20)
    note = models.CharField("备注", max_length=500, blank=True)
    created_at = models.DateTimeField("记录时间", auto_now_add=True)

    class Meta:
        verbose_name = "招领事件"
        verbose_name_plural = "招领事件"
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.item.title}: {self.from_status} -> {self.to_status}"
