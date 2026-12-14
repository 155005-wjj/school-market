from django.contrib import admin

from moderation.models import ModerationAction, Report


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("id", "target_type", "target_id", "report_type", "reporter", "status", "created_at")
    list_filter = ("status", "target_type", "report_type")


@admin.register(ModerationAction)
class ModerationActionAdmin(admin.ModelAdmin):
    list_display = ("target_type", "target_id", "action", "operator", "created_at")
    list_filter = ("action", "target_type")
