from django.test import TestCase

from lostfound.models import Claim, Item
from market.models import Order
from tests.base import CampusTestCase


class ValidationTests(CampusTestCase):
    def test_oversized_keywords_show_messages(self):
        self.login(self.admin)
        response = self.client.get("/items?keyword=" + "长" * 81)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "关键词不能超过 80 个字符")

        response = self.client.get("/products?keyword=" + "长" * 81)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "关键词不能超过 80 个字符")

        response = self.client.get("/manage/users?keyword=" + "长" * 41)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "关键词不能超过 40 个字符")

    def test_oversized_item_status_note(self):
        item = self.make_item()
        self.login(self.owner)
        response = self.client.post(f"/items/{item.id}/status", {
            "action": "close", "note": "长" * 301,
        })
        self.assertEqual(response.status_code, 302)
        item.refresh_from_db()
        self.assertEqual(item.status, "waiting")

    def test_oversized_claim_handover_note(self):
        item = self.make_item()
        self.login(self.buyer)
        self.client.post(f"/items/{item.id}/claims", {"evidence": "提供完整购买记录与物品内部编号"})
        claim = Claim.objects.get(item=item)

        self.login(self.owner)
        response = self.client.post(f"/items/claims/{claim.id}/review", {
            "decision": "approve", "handover_note": "长" * 501,
        })
        self.assertEqual(response.status_code, 302)
        claim.refresh_from_db()
        self.assertEqual(claim.status, "pending")

    def test_oversized_order_note(self):
        product = self.make_product()
        self.login(self.buyer)
        self.client.post(f"/products/{product.id}/orders")
        order = Order.objects.get(product=product)
        self.login(self.seller)
        response = self.client.post(f"/orders/{order.id}/action", {
            "action": "accept", "note": "长" * 501,
        })
        self.assertEqual(response.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, "pending_confirm")

    def test_oversized_admin_reason(self):
        item = self.make_item(review_status="pending")
        self.login(self.admin)
        response = self.client.post(f"/manage/review/item/{item.id}", {
            "decision": "reject", "reason": "长" * 501,
        })
        self.assertEqual(response.status_code, 302)
        item.refresh_from_db()
        self.assertEqual(item.review_status, "pending")

        response = self.client.post(f"/manage/users/{self.other.id}/status", {
            "action": "warn", "reason": "",
        })
        self.assertEqual(response.status_code, 302)
        response = self.client.post(f"/manage/users/{self.other.id}/status", {
            "action": "ban", "reason": "长" * 501,
        })
        self.assertEqual(response.status_code, 302)
        self.other.refresh_from_db()
        self.assertEqual(self.other.status, "active")
