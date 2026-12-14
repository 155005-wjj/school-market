from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q

from accounts.models import User
from core.constants import CAMPUSES, CONDITIONS, PRODUCT_CATEGORIES, TRADE_METHODS


class Product(models.Model):
    class Status(models.TextChoices):
        ON_SALE = "on_sale", "在售"
        OFF_SHELF = "off_shelf", "已下架"
        SOLD = "sold", "已成交"

    class Review(models.TextChoices):
        PENDING = "pending", "待审核"
        APPROVED = "approved", "已通过"
        REJECTED = "rejected", "已驳回"

    seller = models.ForeignKey(User, on_delete=models.CASCADE, related_name="products",
                               verbose_name="卖家")
    title = models.CharField("商品标题", max_length=60)
    category = models.CharField("商品类别", max_length=20,
                                choices=[(c, c) for c in PRODUCT_CATEGORIES])
    original_price = models.DecimalField("原价", max_digits=10, decimal_places=2,
                                         validators=[MinValueValidator(Decimal("0"))])
    price = models.DecimalField("售价", max_digits=10, decimal_places=2,
                                validators=[MinValueValidator(Decimal("0.01"))])
    condition = models.CharField("成色", max_length=20, choices=[(c, c) for c in CONDITIONS])
    trade_method = models.CharField("交易方式", max_length=20,
                                    choices=[(c, c) for c in TRADE_METHODS])
    campus = models.CharField("校区", max_length=20, choices=[(c, c) for c in CAMPUSES])
    location = models.CharField("交易地点", max_length=100)
    description = models.TextField("商品描述", max_length=1000)
    status = models.CharField("状态", max_length=20, choices=Status.choices,
                              default=Status.ON_SALE)
    review_status = models.CharField("审核状态", max_length=10, choices=Review.choices,
                                     default=Review.PENDING)
    review_reason = models.CharField("审核意见", max_length=500, blank=True)
    created_at = models.DateTimeField("发布时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        verbose_name = "二手商品"
        verbose_name_plural = "二手商品"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["review_status", "status", "category", "campus", "price"]),
        ]

    def __str__(self):
        return self.title


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images",
                                verbose_name="商品")
    image = models.ImageField("图片", upload_to="products/%Y/%m")
    created_at = models.DateTimeField("上传时间", auto_now_add=True)

    class Meta:
        verbose_name = "商品图片"
        verbose_name_plural = "商品图片"

    def __str__(self):
        return f"{self.product.title} 的图片"


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING_CONFIRM = "pending_confirm", "待确认"
        PENDING_TRADE = "pending_trade", "待交易"
        COMPLETED = "completed", "已成交"
        CANCELLED = "cancelled", "已取消"
        REFUNDED = "refunded", "已退款"

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="orders",
                                verbose_name="商品")
    seller = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sell_orders",
                               verbose_name="卖家")
    buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="buy_orders",
                              verbose_name="买家")
    amount = models.DecimalField("成交金额", max_digits=10, decimal_places=2,
                                 validators=[MinValueValidator(Decimal("0.01"))])
    trade_location = models.CharField("交易地点", max_length=100)
    status = models.CharField("状态", max_length=20, choices=Status.choices,
                              default=Status.PENDING_CONFIRM)
    seller_confirmed = models.BooleanField("卖家已确认交接", default=False)
    buyer_confirmed = models.BooleanField("买家已确认交接", default=False)
    completed_at = models.DateTimeField("成交时间", null=True, blank=True)
    cancel_reason = models.CharField("取消或退款原因", max_length=500, blank=True)
    responsible_party = models.CharField("责任方", max_length=20, blank=True)
    created_at = models.DateTimeField("下单时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        verbose_name = "交易订单"
        verbose_name_plural = "交易订单"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=~Q(seller=F("buyer")), name="buyer_differs_from_seller"),
            models.UniqueConstraint(
                fields=["product"],
                condition=Q(status__in=["pending_confirm", "pending_trade"]),
                name="one_active_order_per_product",
            ),
        ]
        indexes = [models.Index(fields=["buyer", "seller", "status"])]

    def __str__(self):
        return f"订单 #{self.pk} - {self.product.title}"


class OrderEvent(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="events",
                              verbose_name="订单")
    operator = models.ForeignKey(User, on_delete=models.CASCADE, related_name="order_events",
                                 verbose_name="操作人")
    from_status = models.CharField("原状态", max_length=20)
    to_status = models.CharField("新状态", max_length=20)
    note = models.CharField("备注", max_length=500, blank=True)
    created_at = models.DateTimeField("记录时间", auto_now_add=True)

    class Meta:
        verbose_name = "订单事件"
        verbose_name_plural = "订单事件"
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.order}：{self.from_status} -> {self.to_status}"


class Message(models.Model):
    class Status(models.TextChoices):
        SENT = "sent", "已发送"
        READ = "read", "已读"

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="messages",
                                verbose_name="商品")
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sent_messages",
                               verbose_name="发送人")
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="received_messages",
                                  verbose_name="接收人")
    content = models.TextField("留言内容", max_length=500)
    is_price_inquiry = models.BooleanField("询价留言", default=False)
    status = models.CharField("状态", max_length=10, choices=Status.choices,
                              default=Status.SENT)
    created_at = models.DateTimeField("发送时间", auto_now_add=True)

    class Meta:
        verbose_name = "商品留言"
        verbose_name_plural = "商品留言"
        ordering = ["created_at"]
        constraints = [
            models.CheckConstraint(condition=~Q(sender=F("recipient")),
                                   name="sender_differs_from_recipient"),
        ]

    def __str__(self):
        return f"{self.sender.name} -> {self.recipient.name}: {self.content[:20]}"
