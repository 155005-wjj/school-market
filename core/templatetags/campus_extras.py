from django import template

from core.constants import BADGE_CLASSES, STATUS_LABELS

register = template.Library()


@register.filter
def status_label(value):
    return STATUS_LABELS.get(value, value)


@register.filter
def badge_class(value):
    return BADGE_CLASSES.get(value, "badge")


@register.filter
def money(value):
    try:
        return f"{value:.2f}"
    except (TypeError, ValueError):
        return "0.00"


@register.filter
def mask_phone(value):
    value = value or ""
    if len(value) >= 7:
        return f"{value[:3]}****{value[-4:]}"
    return "***"


@register.filter
def mask_student(value):
    value = value or ""
    if len(value) > 4:
        return f"{value[:2]}****{value[-2:]}"
    return "****"


@register.filter
def get_item(mapping, key):
    if hasattr(mapping, "get"):
        return mapping.get(key)
    return None
