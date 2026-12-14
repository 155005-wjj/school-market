from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import User, notify
from core.constants import CAMPUSES, CONDITIONS, PRODUCT_CATEGORIES
from core.decorators import can_publish_required, not_banned_required
from core.images import normalize_image
from market.forms import ProductForm
from market.models import Message, Order, OrderEvent, Product, ProductImage

MAX_PRODUCT_IMAGES = 9
ACTIVE_ORDER_STATUSES = (Order.Status.PENDING_CONFIRM, Order.Status.PENDING_TRADE)


def _parse_date(value):
    try:
        return timezone.datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _parse_decimal(value):
    try:
        return Decimal((value or "").strip())
    except (InvalidOperation, AttributeError):
        return None


def _record(order, operator, from_status, to_status, note=""):
    return OrderEvent.objects.create(
        order=order,
        operator=operator,
        from_status=from_status,
        to_status=to_status,
        note=note[:500],
    )


def product_list(request):
    keyword = (request.GET.get("keyword") or "").strip()
    if len(keyword) > 80:
        messages.error(request, "关键词不能超过 80 个字符")
        keyword = ""
    category = request.GET.get("category", "")
    campus = request.GET.get("campus", "")
    condition = request.GET.get("condition", "")
    date_from = _parse_date(request.GET.get("date_from", ""))
    date_to = _parse_date(request.GET.get("date_to", ""))
    min_price = _parse_decimal(request.GET.get("min_price", ""))
    max_price = _parse_decimal(request.GET.get("max_price", ""))
    sort = request.GET.get("sort", "latest")

    products = (
        Product.objects.filter(review_status=Product.Review.APPROVED, status=Product.Status.ON_SALE)
        .select_related("seller")
        .prefetch_related("images")
    )
    if category in PRODUCT_CATEGORIES:
        products = products.filter(category=category)
    if campus in CAMPUSES:
        products = products.filter(campus=campus)
    if condition in CONDITIONS:
        products = products.filter(condition=condition)
    if keyword:
        products = products.filter(
            Q(title__icontains=keyword) | Q(description__icontains=keyword)
        )
    if date_from:
        products = products.filter(created_at__date__gte=date_from)
    if date_to:
        products = products.filter(created_at__date__lte=date_to)
    if min_price is not None:
        products = products.filter(price__gte=min_price)
    if max_price is not None:
        products = products.filter(price__lte=max_price)
    orders = {
        "latest": "-created_at",
        "oldest": "created_at",
        "price_asc": "price",
        "price_desc": "-price",
    }
    products = products.order_by(orders.get(sort, "-created_at"))[:60]
    return render(request, "market/list.html", {
        "products": products,
        "total": len(products),
        "filters": {
            "category": category, "campus": campus, "condition": condition,
            "keyword": keyword, "sort": sort, "min_price": request.GET.get("min_price", ""),
            "max_price": request.GET.get("max_price", ""),
            "date_from": request.GET.get("date_from", ""), "date_to": request.GET.get("date_to", ""),
        },
    })


def _participants(product):
    ids = set(
        Message.objects.filter(product=product).values_list("sender_id", "recipient_id")
    )
    flat = {item for pair in ids for item in pair}
    flat |= set(product.orders.values_list("buyer_id", flat=True))
    flat.discard(product.seller_id)
    return User.objects.filter(id__in=flat).order_by("name")


def _visible_messages(product, user):
    if not user.is_authenticated:
        return Message.objects.none()
    base = Message.objects.filter(product=product).select_related("sender", "recipient")
    if user.id == product.seller_id:
        return base
    return base.filter(
        Q(sender=user, recipient=product.seller) | Q(sender=product.seller, recipient=user)
    )


def product_detail(request, product_id):
    product = get_object_or_404(
        Product.objects.select_related("seller").prefetch_related("images"), pk=product_id,
    )
    user = request.user
    is_admin = user.is_authenticated and user.is_admin
    is_seller = user.is_authenticated and user.id == product.seller_id
    if product.review_status != Product.Review.APPROVED and not (is_seller or is_admin):
        raise Http404("商品不存在或正在审核")

    active_order = product.orders.filter(status__in=ACTIVE_ORDER_STATUSES).first()
    my_order = None
    if user.is_authenticated:
        my_order = product.orders.filter(buyer=user).order_by("-created_at").first()
    can_order = (
        user.is_authenticated
        and not is_seller
        and user.status == "active"
        and product.review_status == Product.Review.APPROVED
        and product.status == Product.Status.ON_SALE
        and active_order is None
    )
    participants = _participants(product) if is_seller else None
    can_message = user.is_authenticated and user.status == "active" and (
        (not is_seller)
        or participants.exists()
    )
    return render(request, "market/detail.html", {
        "product": product,
        "is_seller": is_seller,
        "active_order": active_order,
        "my_order": my_order,
        "can_order": can_order,
        "can_message": can_message,
        "participants": participants,
        "conversation": _visible_messages(product, user),
    })


def _save_images(product, files):
    normalized = [normalize_image(upload) for upload in files]
    for content in normalized:
        ProductImage.objects.create(product=product, image=content)


@login_required
@can_publish_required
def product_create(request):
    form = ProductForm(request.POST or None)
    image_error = ""
    if request.method == "POST" and form.is_valid():
        files = request.FILES.getlist("images")
        if len(files) > MAX_PRODUCT_IMAGES:
            image_error = f"最多上传 {MAX_PRODUCT_IMAGES} 张图片"
        else:
            try:
                with transaction.atomic():
                    product = form.save(commit=False)
                    product.seller = request.user
                    product.status = Product.Status.ON_SALE
                    product.review_status = Product.Review.PENDING
                    product.save()
                    _save_images(product, files)
            except ValueError as error:
                image_error = str(error)
            else:
                messages.success(request, "商品发布成功，审核通过后将公开展示")
                return redirect("market:detail", product_id=product.id)
    return render(request, "market/form.html", {
        "form": form, "image_error": image_error, "is_edit": False, "images": [],
    })


@login_required
@can_publish_required
def product_edit(request, product_id):
    product = get_object_or_404(Product, pk=product_id, seller=request.user)
    if product.status == Product.Status.SOLD:
        messages.error(request, "已成交商品不能编辑")
        return redirect("market:detail", product_id=product.id)

    form = ProductForm(request.POST or None, instance=product)
    image_error = ""
    if request.method == "POST" and form.is_valid():
        remove_ids = set(request.POST.getlist("remove_images"))
        existing = list(product.images.all())
        kept = [image for image in existing if str(image.id) not in remove_ids]
        files = request.FILES.getlist("images")
        if len(kept) + len(files) > MAX_PRODUCT_IMAGES:
            image_error = f"图片总数不能超过 {MAX_PRODUCT_IMAGES} 张"
        else:
            try:
                with transaction.atomic():
                    product = form.save(commit=False)
                    product.review_status = Product.Review.PENDING
                    product.review_reason = ""
                    if form.initial.get("review_status") == Product.Review.REJECTED:
                        product.status = Product.Status.ON_SALE
                    product.save()
                    for image in existing:
                        if image.id not in {img.id for img in kept}:
                            image.delete()
                    _save_images(product, files)
            except ValueError as error:
                image_error = str(error)
            else:
                messages.success(request, "修改已保存，需重新审核后公开")
                return redirect("market:detail", product_id=product.id)
    return render(request, "market/form.html", {
        "form": form, "image_error": image_error, "is_edit": True, "images": product.images.all(),
    })


@login_required
@not_banned_required
@require_POST
def product_status(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    if product.seller_id != request.user.id and not request.user.is_admin:
        raise PermissionDenied("只有卖家可以修改商品状态")
    action = request.POST.get("action", "")
    if product.status == Product.Status.SOLD:
        messages.error(request, "已成交商品不能修改上下架状态")
        return redirect("market:detail", product_id=product.id)
    if action == "off" and product.status == Product.Status.ON_SALE:
        product.status = Product.Status.OFF_SHELF
    elif action == "on" and product.status == Product.Status.OFF_SHELF:
        product.status = Product.Status.ON_SALE
    else:
        messages.error(request, "无效的操作")
        return redirect("market:detail", product_id=product.id)
    product.save(update_fields=["status", "updated_at"])
    messages.success(request, "商品状态已更新")
    return redirect("market:detail", product_id=product.id)


@login_required
@not_banned_required
@require_POST
def message_create(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    if product.review_status != Product.Review.APPROVED:
        raise Http404("商品不存在")
    content = (request.POST.get("content") or "").strip()
    if not content:
        messages.error(request, "留言内容不能为空")
        return redirect("market:detail", product_id=product.id)
    if len(content) > 500:
        messages.error(request, "留言内容不能超过 500 个字符")
        return redirect("market:detail", product_id=product.id)

    if request.user.id == product.seller_id:
        recipient_id = request.POST.get("recipient_id", "")
        participant_ids = set(_participants(product).values_list("id", flat=True))
        if not recipient_id.isdigit() or int(recipient_id) not in participant_ids:
            raise PermissionDenied("只能回复与该商品有沟通或订单关系的用户")
        recipient = get_object_or_404(User, pk=int(recipient_id))
    else:
        recipient = product.seller

    Message.objects.create(
        product=product,
        sender=request.user,
        recipient=recipient,
        content=content,
        is_price_inquiry=request.POST.get("is_price_inquiry") == "1",
    )
    notify(recipient, f"{request.user.name} 在「{product.title}」给你留言", f"/products/{product.id}")
    messages.success(request, "留言已发送")
    return redirect("market:detail", product_id=product.id)


@login_required
@not_banned_required
@require_POST
def order_create(request, product_id):
    product = get_object_or_404(Product.objects.select_related("seller"), pk=product_id)
    if product.seller_id == request.user.id:
        messages.error(request, "不能购买自己发布的商品")
        return redirect("market:detail", product_id=product.id)
    if product.review_status != Product.Review.APPROVED or product.status != Product.Status.ON_SALE:
        messages.error(request, "该商品当前不可下单")
        return redirect("market:detail", product_id=product.id)
    try:
        with transaction.atomic():
            locked = Product.objects.select_for_update().get(pk=product.pk)
            if locked.orders.filter(status__in=ACTIVE_ORDER_STATUSES).exists():
                messages.error(request, "该商品已有进行中的订单")
                return redirect("market:detail", product_id=product.id)
            order = Order.objects.create(
                product=locked,
                seller=locked.seller,
                buyer=request.user,
                amount=locked.price,
                trade_location=locked.location,
                status=Order.Status.PENDING_CONFIRM,
            )
            _record(order, request.user, "", Order.Status.PENDING_CONFIRM, "买家提交订单")
    except IntegrityError:
        messages.error(request, "该商品已有进行中的订单")
        return redirect("market:detail", product_id=product.id)

    notify(product.seller, f"{request.user.name} 对你的「{product.title}」下单了", f"/orders/{order.id}")
    messages.success(request, "下单成功，等待卖家确认")
    return redirect("market:order_detail", order_id=order.id)


@login_required
def order_list(request):
    orders = (
        Order.objects.filter(Q(buyer=request.user) | Q(seller=request.user))
        .select_related("product", "buyer", "seller")
        .order_by("-created_at")
    )
    return render(request, "market/orders.html", {"orders": orders})


def _order_for_user(request, order_id):
    order = get_object_or_404(
        Order.objects.select_related("product", "buyer", "seller")
        .prefetch_related("events__operator"),
        pk=order_id,
    )
    if not request.user.is_authenticated:
        raise PermissionDenied("请先登录")
    if request.user.id not in (order.buyer_id, order.seller_id) and not request.user.is_admin:
        raise Http404("订单不存在")
    return order


@login_required
def order_detail(request, order_id):
    order = _order_for_user(request, order_id)
    conversation = Message.objects.filter(
        product=order.product,
    ).filter(
        Q(sender=order.buyer, recipient=order.seller)
        | Q(sender=order.seller, recipient=order.buyer)
    ).select_related("sender", "recipient")
    return render(request, "market/order_detail.html", {
        "order": order,
        "conversation": conversation,
        "is_buyer": request.user.id == order.buyer_id,
        "is_seller": request.user.id == order.seller_id,
        "is_admin": request.user.is_admin,
    })


@login_required
@not_banned_required
@require_POST
def order_action(request, order_id):
    order = _order_for_user(request, order_id)
    action = request.POST.get("action", "")
    note = (request.POST.get("note") or "").strip()
    if len(note) > 500:
        messages.error(request, "备注不能超过 500 个字符")
        return redirect("market:order_detail", order_id=order.id)

    is_buyer = request.user.id == order.buyer_id
    is_seller = request.user.id == order.seller_id
    is_admin = request.user.is_admin

    with transaction.atomic():
        current = Order.objects.select_for_update().get(pk=order.pk)
        old_status = current.status
        changed = True

        if action == "accept":
            if not is_seller or current.status != Order.Status.PENDING_CONFIRM:
                raise PermissionDenied("只有卖家可以确认待确认订单")
            current.status = Order.Status.PENDING_TRADE
            _record(current, request.user, old_status, current.status, note or "卖家确认可售")
            notify(current.buyer, f"订单 #{current.id} 已确认，请按约定完成交易",
                   f"/orders/{current.id}")

        elif action == "handover":
            if not (is_buyer or is_seller) or current.status != Order.Status.PENDING_TRADE:
                raise PermissionDenied("当前不能确认交接")
            if is_buyer:
                current.buyer_confirmed = True
            else:
                current.seller_confirmed = True
            if current.buyer_confirmed and current.seller_confirmed:
                current.status = Order.Status.COMPLETED
                current.completed_at = timezone.now()
                current.product.status = Product.Status.SOLD
                current.product.save(update_fields=["status", "updated_at"])
                message = "双方已确认交接，订单自动成交"
            else:
                message = "已记录你的交接确认，等待对方确认"
            _record(current, request.user, old_status, current.status, note or message)
            notify(current.buyer if is_seller else current.seller,
                   f"订单 #{current.id}：{message}", f"/orders/{current.id}")

        elif action == "cancel":
            if not (is_buyer or is_seller or is_admin):
                raise PermissionDenied("无权取消该订单")
            if current.status not in ACTIVE_ORDER_STATUSES:
                messages.error(request, "当前订单状态不能取消")
                return redirect("market:order_detail", order_id=current.id)
            if not note:
                messages.error(request, "请填写取消原因")
                return redirect("market:order_detail", order_id=current.id)
            current.status = Order.Status.CANCELLED
            current.cancel_reason = note
            current.responsible_party = "平台" if is_admin else ("买家" if is_buyer else "卖家")
            _record(current, request.user, old_status, current.status, note)
            notify(current.buyer if is_seller else current.seller,
                   f"订单 #{current.id} 已取消：{note}", f"/orders/{current.id}")

        elif action == "refund":
            if not is_admin:
                raise PermissionDenied("只有管理员可以裁定退款")
            if current.status != Order.Status.COMPLETED:
                messages.error(request, "只有已成交订单可以退款")
                return redirect("market:order_detail", order_id=current.id)
            if not note:
                messages.error(request, "请填写退款原因")
                return redirect("market:order_detail", order_id=current.id)
            current.status = Order.Status.REFUNDED
            current.cancel_reason = note
            current.responsible_party = "平台裁定"
            current.product.status = Product.Status.OFF_SHELF
            current.product.save(update_fields=["status", "updated_at"])
            _record(current, request.user, old_status, current.status, note)
            for party in (current.buyer, current.seller):
                notify(party, f"订单 #{current.id} 已被平台退款：{note}", f"/orders/{current.id}")
        else:
            changed = False

        if not changed:
            messages.error(request, "无效的订单操作")
            return redirect("market:order_detail", order_id=order.id)
        current.save()

    messages.success(request, "订单状态已更新")
    return redirect("market:order_detail", order_id=order.id)
