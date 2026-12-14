from difflib import SequenceMatcher

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import notify
from core.constants import CAMPUSES, ITEM_CATEGORIES
from core.decorators import can_publish_required, not_banned_required
from core.images import normalize_image
from lostfound.forms import ItemForm
from lostfound.models import Claim, Item, ItemEvent, ItemImage

MAX_ITEM_IMAGES = 6


def _record(item, operator, from_status, to_status, note="", claim=None):
    return ItemEvent.objects.create(
        item=item,
        claim=claim,
        operator=operator,
        from_status=from_status,
        to_status=to_status,
        note=note[:500],
    )


def _parse_date(value):
    try:
        return timezone.datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def item_list(request):
    keyword = (request.GET.get("keyword") or "").strip()
    if len(keyword) > 80:
        messages.error(request, "关键词不能超过 80 个字符")
        keyword = ""
    kind = request.GET.get("kind", "")
    category = request.GET.get("category", "")
    campus = request.GET.get("campus", "")
    date_from = _parse_date(request.GET.get("date_from", ""))
    date_to = _parse_date(request.GET.get("date_to", ""))
    sort = request.GET.get("sort", "latest")

    items = (
        Item.objects.filter(review_status=Item.Review.APPROVED)
        .select_related("owner")
        .prefetch_related("images")
    )
    if kind in dict(Item.Kind.choices):
        items = items.filter(kind=kind)
    if category in ITEM_CATEGORIES:
        items = items.filter(category=category)
    if campus in CAMPUSES:
        items = items.filter(campus=campus)
    if keyword:
        items = items.filter(
            Q(title__icontains=keyword)
            | Q(description__icontains=keyword)
            | Q(brand_model__icontains=keyword)
        )
    if date_from:
        items = items.filter(event_time__date__gte=date_from)
    if date_to:
        items = items.filter(event_time__date__lte=date_to)
    orders = {
        "latest": "-created_at",
        "oldest": "created_at",
        "event": "-event_time",
    }
    items = items.order_by(orders.get(sort, "-created_at"))[:60]
    return render(request, "lostfound/list.html", {
        "items": items,
        "total": len(items),
        "filters": {
            "kind": kind, "category": category, "campus": campus,
            "keyword": keyword, "sort": sort,
            "date_from": request.GET.get("date_from", ""),
            "date_to": request.GET.get("date_to", ""),
        },
    })


def _similar_items(item):
    if item.kind != Item.Kind.LOST:
        return []
    candidates = (
        Item.objects.filter(review_status=Item.Review.APPROVED, kind=Item.Kind.FOUND)
        .exclude(pk=item.pk)
        .prefetch_related("images")[:80]
    )
    scored = []
    for candidate in candidates:
        score = SequenceMatcher(
            None,
            f"{item.title}{item.description}",
            f"{candidate.title}{candidate.description}",
        ).ratio()
        if candidate.category == item.category:
            score += 0.25
        if candidate.campus == item.campus:
            score += 0.15
        if score >= 0.35:
            scored.append((min(score, 0.99), candidate))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [{"percent": int(score * 100), "item": candidate} for score, candidate in scored[:4]]


def item_detail(request, item_id):
    item = get_object_or_404(
        Item.objects.select_related("owner").prefetch_related(
            "images", "claims__applicant", "events__operator",
        ),
        pk=item_id,
    )
    is_admin = request.user.is_authenticated and request.user.is_admin
    is_owner = request.user.is_authenticated and request.user.id == item.owner_id
    if item.review_status != Item.Review.APPROVED and not (is_owner or is_admin):
        raise Http404("信息不存在或正在审核")

    approved_claim = item.claims.filter(status=Claim.Status.APPROVED).first()
    is_claimant = (
        request.user.is_authenticated
        and approved_claim is not None
        and approved_claim.applicant_id == request.user.id
    )
    can_view_contact = is_owner or is_admin or is_claimant

    if is_owner or is_admin:
        claims = item.claims.select_related("applicant", "reviewed_by")
    elif request.user.is_authenticated:
        claims = item.claims.filter(applicant=request.user)
    else:
        claims = item.claims.none()

    pending_exists = item.claims.filter(status=Claim.Status.PENDING).exists()
    can_claim = (
        request.user.is_authenticated
        and not is_owner
        and request.user.status == "active"
        and item.status == Item.Status.WAITING
        and not pending_exists
    )
    pending_claim = item.claims.filter(status=Claim.Status.PENDING).first()
    return render(request, "lostfound/detail.html", {
        "item": item,
        "claims": claims,
        "approved_claim": approved_claim,
        "can_view_contact": can_view_contact,
        "can_claim": can_claim,
        "pending_claim": pending_claim,
        "similar": _similar_items(item),
    })


def _save_images(item, files):
    normalized = [normalize_image(upload) for upload in files]
    for content in normalized:
        ItemImage.objects.create(item=item, image=content)


@login_required
@can_publish_required
def item_create(request):
    form = ItemForm(request.POST or None)
    image_error = ""
    if request.method == "POST" and form.is_valid():
        files = request.FILES.getlist("images")
        if len(files) > MAX_ITEM_IMAGES:
            image_error = f"最多上传 {MAX_ITEM_IMAGES} 张图片"
        else:
            try:
                with transaction.atomic():
                    item = form.save(commit=False)
                    item.owner = request.user
                    item.status = Item.Status.SEARCHING if item.kind == "lost" else Item.Status.WAITING
                    item.review_status = Item.Review.PENDING
                    item.save()
                    _save_images(item, files)
                    _record(item, request.user, "", item.status, "发布招领信息")
            except ValueError as error:
                image_error = str(error)
            else:
                messages.success(request, "发布成功，审核通过后将公开展示")
                return redirect("lostfound:detail", item_id=item.id)
    return render(request, "lostfound/form.html", {
        "form": form, "image_error": image_error, "is_edit": False, "images": [],
    })


@login_required
@can_publish_required
def item_edit(request, item_id):
    item = get_object_or_404(Item, pk=item_id, owner=request.user)
    if item.status in (Item.Status.CLAIMED, Item.Status.FOUND):
        messages.error(request, "已认领或已找回的信息不能编辑")
        return redirect("lostfound:detail", item_id=item.id)

    form = ItemForm(request.POST or None, instance=item)
    image_error = ""
    if request.method == "POST" and form.is_valid():
        remove_ids = request.POST.getlist("remove_images")
        existing = list(item.images.all())
        kept = [image for image in existing if str(image.id) not in remove_ids]
        files = request.FILES.getlist("images")
        if len(kept) + len(files) > MAX_ITEM_IMAGES:
            image_error = f"图片总数不能超过 {MAX_ITEM_IMAGES} 张"
        else:
            try:
                with transaction.atomic():
                    item = form.save(commit=False)
                    item.review_status = Item.Review.PENDING
                    item.review_reason = ""
                    if form.initial.get("review_status") == Item.Review.REJECTED:
                        item.status = item.initial_status
                    item.save()
                    for image in existing:
                        if image.id not in {img.id for img in kept}:
                            image.delete()
                    _save_images(item, files)
                    _record(item, request.user, item.status, item.status, "编辑信息，重新进入审核")
            except ValueError as error:
                image_error = str(error)
            else:
                messages.success(request, "修改已保存，需重新审核后公开")
                return redirect("lostfound:detail", item_id=item.id)
    return render(request, "lostfound/form.html", {
        "form": form, "image_error": image_error, "is_edit": True, "images": item.images.all(),
    })


@login_required
@not_banned_required
@require_POST
def item_status(request, item_id):
    item = get_object_or_404(Item, pk=item_id)
    if item.owner_id != request.user.id and not request.user.is_admin:
        raise PermissionDenied("只有发布人可以修改状态")
    action = request.POST.get("action", "")
    raw_note = (request.POST.get("note") or "").strip()
    if len(raw_note) > 300:
        messages.error(request, "备注不能超过 300 个字符")
        return redirect("lostfound:detail", item_id=item.id)
    note = raw_note
    if action not in ("close", "found"):
        messages.error(request, "无效的操作")
        return redirect("lostfound:detail", item_id=item.id)
    if item.status in (Item.Status.CLAIMED, Item.Status.CLOSED):
        messages.error(request, "当前状态不能执行该操作")
        return redirect("lostfound:detail", item_id=item.id)
    if item.claims.filter(status=Claim.Status.PENDING).exists():
        messages.error(request, "存在待审批的认领申请，请先处理后再修改状态")
        return redirect("lostfound:detail", item_id=item.id)

    with transaction.atomic():
        current = Item.objects.select_for_update().get(pk=item.pk)
        old_status = current.status
        current.status = Item.Status.CLOSED if action == "close" else Item.Status.FOUND
        current.save(update_fields=["status", "updated_at"])
        _record(
            current, request.user, old_status, current.status,
            note or ("发布人主动关闭" if action == "close" else "确认物品已找回"),
        )
    messages.success(request, "状态已更新")
    return redirect("lostfound:detail", item_id=item.id)


@login_required
@not_banned_required
@require_POST
def claim_create(request, item_id):
    item = get_object_or_404(Item, pk=item_id)
    evidence = (request.POST.get("evidence") or "").strip()
    if len(evidence) < 10:
        messages.error(request, "请填写至少 10 个字符的归属佐证")
        return redirect("lostfound:detail", item_id=item.id)
    if len(evidence) > 500:
        messages.error(request, "归属佐证不能超过 500 个字符")
        return redirect("lostfound:detail", item_id=item.id)
    if item.owner_id == request.user.id:
        raise PermissionDenied("不能认领自己发布的信息")
    if item.review_status != Item.Review.APPROVED or item.status != Item.Status.WAITING:
        messages.error(request, "该信息当前不可申请认领")
        return redirect("lostfound:detail", item_id=item.id)

    try:
        with transaction.atomic():
            current = Item.objects.select_for_update().get(pk=item.pk)
            if current.claims.filter(status=Claim.Status.PENDING).exists():
                messages.error(request, "已有待处理申请，请等待发布人处理")
                return redirect("lostfound:detail", item_id=item.id)
            claim = Claim.objects.create(item=current, applicant=request.user, evidence=evidence)
            old_status = current.status
            current.status = Item.Status.REVIEWING
            current.save(update_fields=["status", "updated_at"])
            _record(current, request.user, old_status, current.status,
                    "提交认领申请", claim=claim)
    except IntegrityError:
        messages.error(request, "提交失败，可能已有其他待处理申请")
        return redirect("lostfound:detail", item_id=item.id)

    notify(item.owner, f"{request.user.name} 申请认领「{item.title}」", f"/items/{item.id}")
    messages.success(request, "认领申请已提交，等待发布人审批")
    return redirect("lostfound:detail", item_id=item.id)


@login_required
@not_banned_required
@require_POST
def claim_review(request, claim_id):
    claim = get_object_or_404(
        Claim.objects.select_related("item", "applicant"), pk=claim_id,
    )
    item = claim.item
    if item.owner_id != request.user.id and not request.user.is_admin:
        raise PermissionDenied("只有发布人或管理员可以审批")
    decision = request.POST.get("decision", "")
    note = (request.POST.get("handover_note") or "").strip()
    if len(note) > 500:
        messages.error(request, "交接备注不能超过 500 个字符")
        return redirect("lostfound:detail", item_id=item.id)
    if decision not in ("approve", "reject"):
        messages.error(request, "无效的审批操作")
        return redirect("lostfound:detail", item_id=item.id)
    if decision == "approve" and not note:
        messages.error(request, "通过认领时必须填写交接时间与地点")
        return redirect("lostfound:detail", item_id=item.id)

    with transaction.atomic():
        current = Claim.objects.select_for_update().get(pk=claim.pk)
        if current.status != Claim.Status.PENDING:
            messages.error(request, "该申请已处理")
            return redirect("lostfound:detail", item_id=item.id)
        locked_item = Item.objects.select_for_update().get(pk=item.pk)
        if locked_item.status not in (Item.Status.REVIEWING, Item.Status.WAITING):
            messages.error(request, "该信息当前状态不能审批认领")
            return redirect("lostfound:detail", item_id=item.id)
        old_status = locked_item.status
        if decision == "approve":
            current.status = Claim.Status.APPROVED
            current.handover_note = note
            current.handover_at = timezone.now()
            locked_item.status = Item.Status.CLAIMED
            message = "认领申请已通过，请按约定完成交接"
        else:
            current.status = Claim.Status.REJECTED
            locked_item.status = Item.Status.WAITING
            message = "认领申请未通过，可补充佐证后重新申请"
        current.reviewed_by = request.user
        current.reviewed_at = timezone.now()
        current.save()
        locked_item.save(update_fields=["status", "updated_at"])
        _record(locked_item, request.user, old_status, locked_item.status,
                note or "拒绝认领申请", claim=current)

    notify(claim.applicant, f"你对「{item.title}」的认领申请：{message}", f"/items/{item.id}")
    messages.success(request, "认领审批已完成")
    return redirect("lostfound:detail", item_id=item.id)
