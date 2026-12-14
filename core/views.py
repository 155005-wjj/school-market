from django.db.models import Count, Q, Sum
from django.shortcuts import render
from django.utils import timezone

from accounts.models import User
from lostfound.models import Item
from market.models import Order, Product


def home(request):
    items = (
        Item.objects.filter(review_status="approved")
        .select_related("owner")
        .order_by("-created_at")[:3]
    )
    products = (
        Product.objects.filter(review_status="approved", status="on_sale")
        .select_related("seller")
        .order_by("-created_at")[:3]
    )
    stats = {
        "items": Item.objects.filter(review_status="approved").count(),
        "products": Product.objects.filter(review_status="approved", status="on_sale").count(),
        "orders": Order.objects.filter(status="completed").count(),
        "users": User.objects.count(),
    }
    return render(request, "home.html", {"items": items, "products": products, "stats": stats})


def _error(request, code, message):
    return render(request, "error.html", {"code": code, "message": message}, status=code)


def error_400(request, exception=None):
    return _error(request, 400, "请求内容无效或上传内容过大")


def error_403(request, exception=None):
    return _error(request, 403, str(exception) or "没有操作权限")


def error_404(request, exception=None):
    return _error(request, 404, "页面或记录不存在")
