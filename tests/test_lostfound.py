from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from PIL import Image

from lostfound.models import Claim, Item, ItemImage
from tests.base import CampusTestCase


def png_upload(name="cup.png"):
    buffer = BytesIO()
    Image.new("RGBA", (24, 24), (0, 0, 255, 255)).save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


class LostfoundTests(CampusTestCase):
    def test_create_requires_review_and_filters(self):
        self.login(self.owner)
        response = self.client.post("/items/new", {
            "kind": "found", "title": "蓝色保温杯", "category": "生活用品",
            "event_time": "2026-12-10T10:30", "campus": "中心校区",
            "building": "图书馆", "floor": "三层", "location_detail": "阅览区服务台",
            "description": "杯身有蓝色横纹，底部贴着姓名缩写", "brand_model": "示例品牌",
            "color": "蓝色", "contact_name": "联系人", "contact": "13812345678",
            "storage_location": "图书馆一楼服务台",
        })
        self.assertEqual(response.status_code, 302)
        item = Item.objects.latest("id")
        self.assertEqual(item.status, "waiting")
        self.assertEqual(item.review_status, "pending")
        self.assertEqual(self.client.get(f"/items/{item.id}").status_code, 200)

        self.client.force_login(self.admin)
        self.client.post(f"/manage/review/item/{item.id}", {
            "decision": "approve", "reason": "",
        })
        item.refresh_from_db()
        self.assertEqual(item.review_status, "approved")
        self.client.post("/auth/logout")
        self.assertEqual(self.client.get(f"/items/{item.id}").status_code, 200)

    def test_pending_item_hidden_and_xss_escaped(self):
        item = self.make_item(review_status="pending", title="<script>alert('item')</script>")
        self.assertEqual(self.client.get(f"/items/{item.id}").status_code, 404)
        item.review_status = "approved"
        item.save(update_fields=["review_status"])
        response = self.client.get(f"/items/{item.id}")
        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertNotIn("<script>alert('item')</script>", content)
        self.assertIn("&lt;script&gt;", content)
        self.assertIn("138****5678", content)
        self.assertNotIn("13812345678", content)

        response = self.client.get("/items?kind=found&category=生活用品&campus=中心校区&keyword=横纹")
        self.assertContains(response, "&lt;script&gt;")
        response = self.client.get("/items?kind=lost&category=电子数码")
        self.assertNotContains(response, "&lt;script&gt;")

    def test_edit_resets_review_and_owner_only(self):
        item = self.make_item()
        self.login(self.owner)
        response = self.client.post(f"/items/{item.id}/edit", {
            "kind": "found", "title": "审核后替换的物品标题", "category": "生活用品",
            "event_time": "2026-12-10T10:30", "campus": "中心校区",
            "building": "图书馆", "floor": "三层", "location_detail": "阅览区服务台",
            "description": "审核后替换的详细描述内容", "brand_model": "",
            "color": "蓝色", "contact_name": "联系人", "contact": "13812345678",
            "storage_location": "",
        })
        self.assertEqual(response.status_code, 302)
        item.refresh_from_db()
        self.assertEqual(item.review_status, "pending")
        self.client.post("/auth/logout")
        self.assertEqual(self.client.get(f"/items/{item.id}").status_code, 404)

        self.login(self.other)
        response = self.client.post(f"/items/{item.id}/edit", {"title": "越权修改"})
        self.assertIn(response.status_code, (403, 404))

    def test_claim_reject_reapply_approve_and_privacy(self):
        item = self.make_item()
        evidence = "杯盖内侧刻有特殊编号，购买记录也可提供<script>x</script>"
        self.login(self.buyer)
        response = self.client.post(f"/items/{item.id}/claims", {"evidence": evidence})
        self.assertEqual(response.status_code, 302)
        item.refresh_from_db()
        self.assertEqual(item.status, "reviewing")
        claim = Claim.objects.get(item=item)
        self.assertEqual(Claim.objects.filter(item=item).count(), 1)

        self.login(self.other)
        self.client.post(f"/items/{item.id}/claims", {"evidence": "另一位用户尝试重复提交认领申请"})
        self.assertEqual(Claim.objects.filter(item=item).count(), 1)
        response = self.client.post(f"/items/claims/{claim.id}/review", {
            "decision": "approve", "handover_note": "无权审批",
        })
        self.assertEqual(response.status_code, 403)

        self.login(self.owner)
        self.client.post(f"/items/claims/{claim.id}/review", {"decision": "reject"})
        claim.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(claim.status, "rejected")
        self.assertEqual(item.status, "waiting")

        self.login(self.buyer)
        self.client.post(f"/items/{item.id}/claims", {"evidence": "补充购买凭证和杯底编号后重新申请"})
        second = Claim.objects.get(item=item, status="pending")
        self.login(self.owner)
        handover = "12 月 15 日 18 点在图书馆北门值班室交接"
        self.client.post(f"/items/claims/{second.id}/review", {
            "decision": "approve", "handover_note": handover,
        })
        item.refresh_from_db()
        self.assertEqual(item.status, "claimed")

        self.login(self.buyer)
        page = self.client.get(f"/items/{item.id}").content.decode()
        self.assertIn(handover, page)
        self.assertIn("13812345678", page)
        self.assertIn("&lt;script&gt;", page)

        self.client.post("/auth/logout")
        page = self.client.get(f"/items/{item.id}").content.decode()
        self.assertNotIn(handover, page)
        self.assertNotIn("13812345678", page)

    def test_banned_user_cannot_write(self):
        item = self.make_item()
        self.owner.status = "banned"
        self.owner.save(update_fields=["status"])
        self.buyer.status = "banned"
        self.buyer.save(update_fields=["status"])
        self.login(self.owner)
        response = self.client.post(f"/items/{item.id}/status", {"action": "close"})
        self.assertEqual(response.status_code, 403)
        self.login(self.buyer)
        response = self.client.post(f"/items/{item.id}/claims", {"evidence": "封禁用户不能认领物品"})
        self.assertEqual(response.status_code, 403)

    def test_image_validation(self):
        self.login(self.owner)
        base = {
            "kind": "found", "title": "带图片的杯子", "category": "生活用品",
            "event_time": "2026-12-10T10:30", "campus": "中心校区",
            "building": "图书馆", "floor": "三层", "location_detail": "阅览区服务台",
            "description": "杯身有蓝色横纹，底部贴着姓名缩写", "brand_model": "",
            "color": "蓝色", "contact_name": "联系人", "contact": "13812345678",
            "storage_location": "",
        }
        fake = SimpleUploadedFile("fake.png", b"this is not an image", content_type="image/png")
        response = self.client.post("/items/new", {**base, "images": fake})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "图片无法读取")
        self.assertEqual(Item.objects.count(), 0)

        response = self.client.post("/items/new", {**base, "images": png_upload()})
        self.assertEqual(response.status_code, 302)
        item = Item.objects.latest("id")
        self.assertEqual(item.images.count(), 1)
        self.assertTrue(item.images.first().image.name.endswith(".png"))
