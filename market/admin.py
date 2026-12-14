from django.contrib import admin

from market.models import Message, Order, OrderEvent, Product, ProductImage


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("title", "seller", "price", "status", "review_status", "created_at")
    list_filter = ("status", "review_status", "category", "campus")
    search_fields = ("title", "description", "seller__username")
    inlines = [ProductImageInline]


class OrderEventInline(admin.TabularInline):
    model = OrderEvent
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "buyer", "seller", "amount", "status", "created_at")
    list_filter = ("status",)
    inlines = [OrderEventInline]


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("product", "sender", "recipient", "content", "created_at")
