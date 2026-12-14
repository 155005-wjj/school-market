from django.contrib import admin

from lostfound.models import Claim, Item, ItemEvent, ItemImage


class ItemImageInline(admin.TabularInline):
    model = ItemImage
    extra = 0


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "owner", "status", "review_status", "created_at")
    list_filter = ("kind", "status", "review_status", "campus")
    search_fields = ("title", "description", "owner__username")
    inlines = [ItemImageInline]


@admin.register(Claim)
class ClaimAdmin(admin.ModelAdmin):
    list_display = ("item", "applicant", "status", "reviewed_by", "created_at")
    list_filter = ("status",)


@admin.register(ItemEvent)
class ItemEventAdmin(admin.ModelAdmin):
    list_display = ("item", "operator", "from_status", "to_status", "created_at")
