from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.forms import LoginForm, RegisterForm
from accounts.models import Notification, User


def _open_setup_allowed():
    return not User.objects.filter(role=User.Role.ADMIN).exists()


def register(request):
    if request.user.is_authenticated:
        return redirect("core:home")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        user = User.objects.create_user(
            username=data["student_no"],
            password=data["password"],
            name=data["name"],
            phone=data["phone"],
        )
        login(request, user)
        messages.success(request, "注册成功，欢迎加入校园平台")
        return redirect("core:home")
    return render(request, "accounts/register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("core:home")
    form = LoginForm(request.POST or None, request=request)
    if request.method == "POST" and form.is_valid():
        login(request, form.cleaned_data["user"])
        messages.success(request, "登录成功")
        return redirect("core:home")
    return render(request, "accounts/login.html", {"form": form})


@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, "已安全退出")
    return redirect("core:home")


def setup(request):
    if not _open_setup_allowed():
        raise Http404("管理员已初始化")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        user = User.objects.create_user(
            username=data["student_no"],
            password=data["password"],
            name=data["name"],
            phone=data["phone"],
            role=User.Role.ADMIN,
            is_staff=True,
            is_superuser=True,
        )
        login(request, user)
        messages.success(request, "管理员初始化成功")
        return redirect("moderation:dashboard")
    return render(request, "accounts/setup.html", {"form": form})


@login_required
def profile(request):
    items = request.user.items.select_related("owner").order_by("-created_at")[:20]
    claims = (
        request.user.claims.select_related("item", "item__owner", "reviewed_by")
        .order_by("-created_at")[:20]
    )
    from lostfound.models import Claim

    incoming = (
        Claim.objects.filter(item__owner=request.user)
        .select_related("item", "applicant")
        .order_by("-created_at")[:20]
    )
    orders = (
        request.user.buy_orders.select_related("product", "seller")
        .order_by("-created_at")[:10]
    )
    sell_orders = (
        request.user.sell_orders.select_related("product", "buyer")
        .order_by("-created_at")[:10]
    )
    reports = request.user.reports.order_by("-created_at")[:10]
    notifications = request.user.notifications.order_by("-created_at")[:30]
    return render(request, "accounts/profile.html", {
        "items": items,
        "claims": claims,
        "incoming": incoming,
        "orders": orders,
        "sell_orders": sell_orders,
        "reports": reports,
        "notifications": notifications,
    })


@login_required
@require_POST
def notification_read(request, notification_id):
    notification = get_object_or_404(Notification, pk=notification_id, user=request.user)
    notification.status = Notification.Status.READ
    notification.save(update_fields=["status"])
    return redirect("accounts:profile")
