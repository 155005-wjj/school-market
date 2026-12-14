from django.contrib import admin

from accounts.models import Notification, User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("username", "name", "phone", "role", "status", "date_joined")
    search_fields = ("username", "name", "phone")
    list_filter = ("role", "status")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("user", "content", "status", "created_at")
    list_filter = ("status",)
