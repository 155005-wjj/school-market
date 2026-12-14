from django.test import TestCase

from accounts.models import User
from lostfound.models import Item
from market.models import Order, Product
from moderation.models import ModerationAction, Report
from tests.base import CampusTestCase


class ModerationTests(CampusTestCase):
    def test_admin_pages_and_permissions(self):
        self.login(self.admin)
        for path in (
            "/manage/", "/manage/review", "/manage/reports", "/manage/users",
            "/manage/orders", "/manage/?campus=中心校区&category=电子数码",
        ):
            self.assertEqual(self.client.get(path).status_code, 200, path)

        self.login(self.buyer)
        self.assertEqual(self.client.get("/manage/").status_code, 403)
        self.assertEqual(self.client.get("/manage/users").status_code, 403)

    def test_report_accept_and_remove_product(self):
        product = self.make_product()
        self.login(self.buyer)
        response = self.client.post(f"/manage/reports/new/product/{product.id}", {
            "report_type": "虚假信息", "description": "商品实物与图片和描述明显不符",
        })
        self.assertEqual(response.status_code, 302)
        report = Report.objects.get(target_type="product", target_id=product.id)

        self.login(self.admin)
        self.client.post(f"/manage/reports/{report.id}/action", {"action": "accept"})
        report.refresh_from_db()
        self.assertEqual(report.status, "reviewing")

        response = self.client.post(f"/manage/reports/{report.id}/action", {
            "action": "remove", "reason": "核实描述严重不符，下架整改",
        })
        self.assertEqual(response.status_code, 302)
        report.refresh_from_db()
        product.refresh_from_db()
        self.assertEqual(report.status, "resolved")
        self.assertEqual(product.status, "off_shelf")
        self.assertEqual(product.review_status, "rejected")
        self.assertEqual(ModerationAction.objects.filter(report=report).count(), 2)
        self.assertEqual(self.client.get(f"/manage/reports/{report.id}").status_code, 200)

    def test_order_report_ban_target_validation(self):
        product = self.make_product()
        self.login(self.buyer)
        self.client.post(f"/products/{product.id}/orders")
        order = Order.objects.get(product=product)
        self.client.post(f"/manage/reports/new/order/{order.id}", {
            "report_type": "欺诈", "description": "卖家要求脱离平台付款",
        })
        report = Report.objects.get(target_type="order", target_id=order.id)

        self.login(self.admin)
        response = self.client.post(f"/manage/reports/{report.id}/action", {
            "action": "ban", "reason": "尝试封禁无关用户", "target_user_id": self.other.id,
        })
        self.assertEqual(response.status_code, 302)
        self.seller.refresh_from_db()
        self.assertEqual(self.seller.status, "active")

        response = self.client.post(f"/manage/reports/{report.id}/action", {
            "action": "ban", "reason": "核实存在平台外诈骗行为",
            "target_user_id": self.seller.id,
        })
        self.assertEqual(response.status_code, 302)
        self.seller.refresh_from_db()
        self.assertEqual(self.seller.status, "banned")

    def test_user_restriction_ban_unban(self):
        item = self.make_item(owner=self.other)
        self.login(self.admin)
        response = self.client.post(f"/manage/users/{self.other.id}/status", {
            "action": "restrict", "reason": "多次发布无关信息",
        })
        self.assertEqual(response.status_code, 302)
        self.other.refresh_from_db()
        self.assertEqual(self.other.status, "restricted")

        self.login(self.other)
        self.assertEqual(self.client.post("/items/new", {}).status_code, 403)
        self.assertEqual(self.client.post("/products/new", {}).status_code, 403)
        self.assertEqual(self.client.post(f"/items/{item.id}/edit", {}).status_code, 403)

        self.login(self.admin)
        self.client.post(f"/manage/users/{self.other.id}/status", {
            "action": "ban", "reason": "继续违规",
        })
        self.other.refresh_from_db()
        self.assertEqual(self.other.status, "banned")
        self.client.post(f"/manage/users/{self.other.id}/status", {
            "action": "unban", "reason": "整改完成",
        })
        self.other.refresh_from_db()
        self.assertEqual(self.other.status, "active")

        response = self.client.post(f"/manage/users/{self.admin.id}/status", {
            "action": "ban", "reason": "不能封禁管理员",
        })
        self.assertEqual(response.status_code, 403)

    def test_item_report_remove_and_ban_owner(self):
        item = self.make_item()
        self.login(self.buyer)
        self.client.post(f"/manage/reports/new/item/{item.id}", {
            "report_type": "虚假信息", "description": "多次核实为虚假招领信息",
        })
        report = Report.objects.get(target_type="item", target_id=item.id)

        self.login(self.admin)
        response = self.client.post(f"/manage/reports/{report.id}/action", {
            "action": "ban", "reason": "恶意发布虚假招领信息",
        })
        self.assertEqual(response.status_code, 302)
        item.refresh_from_db()
        self.owner.refresh_from_db()
        self.assertEqual(item.status, "closed")
        self.assertEqual(item.review_status, "rejected")
        self.assertEqual(self.owner.status, "banned")

    def test_blocked_actions_for_regular_user(self):
        self.login(self.other)
        self.assertEqual(self.client.post("/manage/review/item/1", {"decision": "approve"}).status_code, 403)
        self.assertEqual(self.client.get("/manage/reports").status_code, 403)
