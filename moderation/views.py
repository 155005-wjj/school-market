from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import User, notify
from core.constants import CAMPUSES, ITEM_CATEGORIES, PRODUCT_CATEGORIES, REPORT_TYPES
from core.decorators import admin_required, not_banned_required
from lostfound.models import Item
from market.models import Order, Product
from moderation.models import ModerationAction, Report


def _action(operator, target_type, target_id, action, reason,
            before_status="", after_status="", report=None):
    return ModerationAction.objects.create(
        report=report,
        target_type=target_type,
        target_id=target_id,
        operator=operator,
        action=action,
        reason=(reason or "")[:500],
        before_status=before_status,
        after_status=after_status,
    )


@admin_required
def dashboard(request):
    campus = request.GET.get("campus", "")
    category = request.GET.get("category", "")
    item_filters = Q()
    product_filters = Q()
    if campus in CAMPUSES:
        item_filters &= Q(campus=campus)
        product_filters &= Q(campus=campus)
    if category in ITEM_CATEGORIES:
        item_filters &= Q(category=category)
    if category in PRODUCT_CATEGORIES:
        product_filters &= Q(category=category)

    items = Item.objects.filter(item_filters)
    products = Product.objects.filter(product_filters)
    orders = Order.objects.all()

    item_total = items.count()
    claimed_total = items.filter(status=Item.Status.CLAIMED).count()
    completed_orders = orders.filter(status=Order.Status.COMPLETED)
    revenue = completed_orders.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")

    today = timezone.now().date()
    trend = []
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        trend.append({
            "label": day.strftime("%m-%d"),
            "items": items.filter(created_at__date=day).count(),
            "products": products.filter(created_at__date=day).count(),
            "orders": completed_orders.filter(completed_at__date=day).count(),
        })
    max_item = max([row["items"] for row in trend] + [1])
    max_product = max([row["products"] for row in trend] + [1])
    max_order = max([row["orders"] for row in trend] + [1])
    for row in trend:
        row["item_height"] = int(row["items"] / max_item * 100)
        row["product_height"] = int(row["products"] / max_product * 100)
        row["order_height"] = int(row["orders"] / max_order * 100)

    recovery_stats = []
    for name in ITEM_CATEGORIES:
        subset = items.filter(category=name)
        lost_count = subset.filter(kind=Item.Kind.LOST).count()
        found_count = subset.filter(kind=Item.Kind.FOUND).count()
        claimed_count = subset.filter(status=Item.Status.CLAIMED).count()
        rate = (claimed_count / found_count * 100) if found_count else 0
        recovery_stats.append({
            "category": name, "lost": lost_count, "found": found_count,
            "claimed": claimed_count, "rate": round(rate, 1),
        })

    sales_stats = []
    for name in PRODUCT_CATEGORIES:
        subset = products.filter(category=name)
        sold = subset.filter(status=Product.Status.SOLD).count()
        published = subset.count()
        rate = (sold / published * 100) if published else 0
        amount = (
            Order.objects.filter(product__in=subset, status=Order.Status.COMPLETED)
            .aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        )
        sales_stats.append({
            "category": name, "published": published, "sold": sold,
            "rate": round(rate, 1), "amount": amount,
        })

    context = {
        "stats": {
            "items": item_total,
            "lost": items.filter(kind=Item.Kind.LOST).count(),
            "found": items.filter(kind=Item.Kind.FOUND).count(),
            "claimed": claimed_total,
            "claim_rate": round(claimed_total / item_total * 100, 1) if item_total else 0,
            "products": products.count(),
            "on_sale": products.filter(status=Product.Status.ON_SALE).count(),
            "sold": products.filter(status=Product.Status.SOLD).count(),
            "completed_orders": completed_orders.count(),
            "revenue": revenue,
            "users": User.objects.count(),
            "pending_reviews": items.filter(review_status=Item.Review.PENDING).count()
            + products.filter(review_status=Product.Review.PENDING).count(),
            "pending_reports": Report.objects.filter(
                status__in=[Report.Status.SUBMITTED, Report.Status.REVIEWING]
            ).count(),
        },
        "trend": trend,
        "recovery_stats": recovery_stats,
        "sales_stats": sales_stats,
        "filters": {"campus": campus, "category": category},
    }
    return render(request, "moderation/dashboard.html", context)


@admin_required
def review_list(request):
    items = (
        Item.objects.filter(review_status=Item.Review.PENDING)
        .select_related("owner").prefetch_related("images").order_by("created_at")
    )
    products = (
        Product.objects.filter(review_status=Product.Review.PENDING)
        .select_related("seller").prefetch_related("images").order_by("created_at")
    )
    return render(request, "moderation/review.html", {"items": items, "products": products})


@admin_required
@require_POST
def review_action(request, target_type, target_id):
    if target_type not in ("item", "product"):
        raise Http404("审核对象不存在")
    decision = request.POST.get("decision", "")
    reason = (request.POST.get("reason") or "").strip()
    if decision not in ("approve", "reject"):
        messages.error(request, "无效的审核操作")
        return redirect("moderation:review")
    if len(reason) > 500:
        messages.error(request, "审核意见不能超过 500 个字符")
        return redirect("moderation:review")
    if decision == "reject" and not reason:
        messages.error(request, "驳回时必须填写审核意见")
        return redirect("moderation:review")

    model = Item if target_type == "item" else Product
    obj = get_object_or_404(model, pk=target_id)
    with transaction.atomic():
        before = obj.review_status
        obj.review_status = "approved" if decision == "approve" else "rejected"
        obj.review_reason = reason
        if decision == "reject" and target_type == "product":
            obj.status = Product.Status.OFF_SHELF
        obj.save()
        _action(
            request.user, target_type, obj.pk,
            "审核通过" if decision == "approve" else "审核驳回",
            reason, before, obj.review_status,
        )
    target_label = "招领信息" if target_type == "item" else "商品"
    notify(
        obj.owner if target_type == "item" else obj.seller,
        f"你的{target_label}「{obj.title}」审核结果："
        + ("已通过" if decision == "approve" else f"已驳回（{reason}）"),
        f"/items/{obj.pk}" if target_type == "item" else f"/products/{obj.pk}",
    )
    messages.success(request, "审核操作已完成")
    return redirect("moderation:review")


@admin_required
def report_list(request):
    status = request.GET.get("status", "")
    reports = Report.objects.select_related("reporter", "handled_by")
    if status in dict(Report.Status.choices):
        reports = reports.filter(status=status)
    return render(request, "moderation/reports.html", {
        "reports": reports[:100],
        "status": status,
        "statuses": Report.Status.choices,
    })


def _report_target(report):
    if report.target_type == Report.TargetType.ITEM:
        return Item.objects.filter(pk=report.target_id).select_related("owner").first()
    if report.target_type == Report.TargetType.PRODUCT:
        return Product.objects.filter(pk=report.target_id).select_related("seller").first()
    if report.target_type == Report.TargetType.ORDER:
        return (
            Order.objects.filter(pk=report.target_id)
            .select_related("product", "buyer", "seller").first()
        )
    return None


def _target_owner(target, target_type):
    if target is None:
        return None
    if target_type == Report.TargetType.ITEM:
        return target.owner
    if target_type == Report.TargetType.PRODUCT:
        return target.seller
    return None


@admin_required
def report_detail(request, report_id):
    report = get_object_or_404(
        Report.objects.select_related("reporter", "handled_by"), pk=report_id,
    )
    target = _report_target(report)
    actions = report.actions.select_related("operator")
    return render(request, "moderation/report_detail.html", {
        "report": report,
        "target": target,
        "actions": actions,
    })


@admin_required
@require_POST
def report_action(request, report_id):
    report = get_object_or_404(Report, pk=report_id)
    action = request.POST.get("action", "")
    reason = (request.POST.get("reason") or "").strip()
    if len(reason) > 500:
        messages.error(request, "处理说明不能超过 500 个字符")
        return redirect("moderation:report_detail", report_id=report.id)

    target = _report_target(report)
    if target is None:
        messages.error(request, "被举报对象已不存在")
        return redirect("moderation:report_detail", report_id=report.id)

    with transaction.atomic():
        current = Report.objects.select_for_update().get(pk=report.id)
        before = current.status
        if current.status in (Report.Status.RESOLVED, Report.Status.REJECTED):
            messages.error(request, "该举报已处理完毕")
            return redirect("moderation:report_detail", report_id=current.id)
        if action == "accept":
            if current.status != Report.Status.SUBMITTED:
                messages.error(request, "该举报已受理或已处理")
                return redirect("moderation:report_detail", report_id=current.id)
            current.status = Report.Status.REVIEWING
            current.handled_by = request.user
            current.handled_at = timezone.now()
            current.save()
            _action(request.user, current.target_type, current.target_id, "受理举报",
                    reason or "开始核查", before, current.status, report=current)
            messages.success(request, "举报已受理")
            return redirect("moderation:report_detail", report_id=current.id)

        if action in ("reject", "keep"):
            if not reason:
                messages.error(request, "请填写处理说明")
                return redirect("moderation:report_detail", report_id=current.id)
            current.status = Report.Status.REJECTED
            current.result = reason
            current.handled_by = request.user
            current.handled_at = timezone.now()
            current.save()
            _action(request.user, current.target_type, current.target_id, "举报不成立",
                    reason, before, current.status, report=current)
            notify(current.reporter, f"你的举报 #{current.id} 已处理：{reason}",
                   f"/manage/reports/created/{current.id}")
            messages.success(request, "举报已驳回")
            return redirect("moderation:report_detail", report_id=current.id)

        if action == "remove":
            if not reason:
                messages.error(request, "请填写下架或处置原因")
                return redirect("moderation:report_detail", report_id=current.id)
            if current.target_type == Report.TargetType.ITEM:
                target.status = Item.Status.CLOSED
                target.review_status = Item.Review.REJECTED
                target.review_reason = reason
                target.save(update_fields=["status", "review_status", "review_reason", "updated_at"])
            elif current.target_type == Report.TargetType.PRODUCT:
                target.status = Product.Status.OFF_SHELF
                target.review_status = Product.Review.REJECTED
                target.review_reason = reason
                target.save(update_fields=["status", "review_status", "review_reason", "updated_at"])
            else:
                target.status = Order.Status.CANCELLED
                target.cancel_reason = reason
                target.responsible_party = "平台裁定"
                target.save(update_fields=["status", "cancel_reason", "responsible_party", "updated_at"])
            current.status = Report.Status.RESOLVED
            current.result = reason
            current.handled_by = request.user
            current.handled_at = timezone.now()
            current.save()
            _action(request.user, current.target_type, current.target_id, "下架违规内容",
                    reason, before, current.status, report=current)
            notify(current.reporter, f"你的举报 #{current.id} 已核实处置：{reason}",
                   f"/manage/reports/created/{current.id}")
            messages.success(request, "违规内容已下架")
            return redirect("moderation:report_detail", report_id=current.id)

        if action == "ban":
            if not reason:
                messages.error(request, "请填写封禁原因")
                return redirect("moderation:report_detail", report_id=current.id)
            if current.target_type == Report.TargetType.ORDER:
                raw_user = request.POST.get("target_user_id", "")
                if not raw_user.isdigit() or int(raw_user) not in (
                    target.buyer_id, target.seller_id,
                ):
                    messages.error(request, "只能封禁该订单的买家或卖家")
                    return redirect("moderation:report_detail", report_id=current.id)
                target_user = User.objects.get(pk=int(raw_user))
            else:
                target_user = _target_owner(target, current.target_type)
            if target_user is None or target_user.role == User.Role.ADMIN:
                messages.error(request, "无效的封禁对象")
                return redirect("moderation:report_detail", report_id=current.id)
            before_user = target_user.status
            target_user.status = User.Status.BANNED
            target_user.save(update_fields=["status"])
            if current.target_type == Report.TargetType.ITEM:
                target.status = Item.Status.CLOSED
                target.review_status = Item.Review.REJECTED
                target.review_reason = reason
                target.save(update_fields=["status", "review_status", "review_reason", "updated_at"])
            elif current.target_type == Report.TargetType.PRODUCT:
                target.status = Product.Status.OFF_SHELF
                target.review_status = Product.Review.REJECTED
                target.review_reason = reason
                target.save(update_fields=["status", "review_status", "review_reason", "updated_at"])
            current.status = Report.Status.RESOLVED
            current.result = reason
            current.handled_by = request.user
            current.handled_at = timezone.now()
            current.save()
            _action(request.user, "user", target_user.pk,
                    "封禁账号", reason, before_user, target_user.status, report=current)
            notify(target_user, f"你的账号已被封禁：{reason}", "")
            notify(current.reporter, f"你的举报 #{current.id} 已核实处置：{reason}",
                   f"/manage/reports/created/{current.id}")
            messages.success(request, "账号已封禁")
            return redirect("moderation:report_detail", report_id=current.id)

    messages.error(request, "无效的举报处置操作")
    return redirect("moderation:report_detail", report_id=report.id)


@admin_required
def user_list(request):
    keyword = (request.GET.get("keyword") or "").strip()
    if len(keyword) > 40:
        messages.error(request, "关键词不能超过 40 个字符")
        keyword = ""
    status = request.GET.get("status", "")
    users = User.objects.all()
    if keyword:
        users = users.filter(
            Q(username__icontains=keyword) | Q(name__icontains=keyword) | Q(phone__icontains=keyword)
        )
    if status in dict(User.Status.choices):
        users = users.filter(status=status)
    return render(request, "moderation/users.html", {
        "users": users.annotate(
            item_count=Count("items", distinct=True),
            product_count=Count("products", distinct=True),
        )[:100],
        "keyword": keyword,
        "status": status,
        "statuses": User.Status.choices,
    })


@admin_required
@require_POST
def user_status(request, user_id):
    target = get_object_or_404(User, pk=user_id)
    action = request.POST.get("action", "")
    reason = (request.POST.get("reason") or "").strip()
    if len(reason) > 500:
        messages.error(request, "处理原因不能超过 500 个字符")
        return redirect("moderation:users")
    if target.role == User.Role.ADMIN:
        raise PermissionDenied("不能修改管理员账号状态")
    if not reason:
        messages.error(request, "请填写处理原因")
        return redirect("moderation:users")

    mapping = {
        "restrict": User.Status.RESTRICTED,
        "ban": User.Status.BANNED,
        "unban": User.Status.ACTIVE,
    }
    before = target.status
    if action == "warn":
        notify(target, f"平台提醒：{reason}", "")
        _action(request.user, "user", target.pk, "警告用户", reason, before, before)
        messages.success(request, "已向该用户发送警告")
        return redirect("moderation:users")
    if action not in mapping:
        messages.error(request, "无效的用户操作")
        return redirect("moderation:users")

    target.status = mapping[action]
    target.save(update_fields=["status"])
    _action(request.user, "user", target.pk,
            {"restrict": "限制发布", "ban": "封禁账号", "unban": "解除限制"}[action],
            reason, before, target.status)
    notify(target, f"账号状态已更新为「{target.get_status_display()}」：{reason}", "")
    messages.success(request, "用户状态已更新")
    return redirect("moderation:users")


@admin_required
def order_list(request):
    orders = (
        Order.objects.select_related("product", "buyer", "seller").order_by("-created_at")[:100]
    )
    return render(request, "moderation/orders.html", {"orders": orders})


@login_required
@not_banned_required
def report_create(request, target_type, target_id):
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    if target_type not in dict(Report.TargetType.choices):
        raise Http404("举报对象不存在")
    target = _report_target(Report(target_type=target_type, target_id=target_id))
    if target is None:
        raise Http404("举报对象不存在")

    if target_type == Report.TargetType.ITEM:
        visible = target.review_status == Item.Review.APPROVED or target.owner_id == request.user.id
        if target.owner_id == request.user.id:
            raise PermissionDenied("不能举报自己发布的信息")
    elif target_type == Report.TargetType.PRODUCT:
        visible = (
            target.review_status == Product.Review.APPROVED or target.seller_id == request.user.id
        )
        if target.seller_id == request.user.id:
            raise PermissionDenied("不能举报自己发布的商品")
    else:
        visible = request.user.id in (target.buyer_id, target.seller_id) or request.user.is_admin
    if not visible:
        raise Http404("举报对象不存在")

    if request.method == "POST":
        report_type = request.POST.get("report_type", "")
        description = (request.POST.get("description") or "").strip()
        if report_type not in REPORT_TYPES:
            messages.error(request, "请选择举报类型")
        elif len(description) < 10:
            messages.error(request, "举报说明至少 10 个字符")
        elif len(description) > 500:
            messages.error(request, "举报说明不能超过 500 个字符")
        else:
            report = Report.objects.create(
                reporter=request.user,
                target_type=target_type,
                target_id=target_id,
                report_type=report_type,
                description=description,
            )
            messages.success(request, "举报已提交，平台会尽快处理")
            return redirect("moderation:report_created", report_id=report.id)

    return render(request, "moderation/report_form.html", {
        "target": target,
        "target_type": target_type,
        "target_id": target_id,
        "report_types": REPORT_TYPES,
        "form_data": request.POST if request.method == "POST" else {},
    })


@login_required
def report_created(request, report_id):
    report = get_object_or_404(Report, pk=report_id, reporter=request.user)
    return render(request, "moderation/report_created.html", {"report": report})
