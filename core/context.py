from core import constants


def site_context(request):
    user = getattr(request, "user", None)
    unread_count = 0
    if user is not None and user.is_authenticated:
        unread_count = user.notifications.filter(status="unread").count()
    return {
        "CAMPUSES": constants.CAMPUSES,
        "ITEM_CATEGORIES": constants.ITEM_CATEGORIES,
        "PRODUCT_CATEGORIES": constants.PRODUCT_CATEGORIES,
        "CONDITIONS": constants.CONDITIONS,
        "TRADE_METHODS": constants.TRADE_METHODS,
        "REPORT_TYPES": constants.REPORT_TYPES,
        "unread_count": unread_count,
    }
