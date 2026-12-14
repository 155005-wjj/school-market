from django.test import TestCase

from market.models import Message, Order
from tests.base import CampusTestCase


class MarketTests(CampusTestCase):
    def test_product_prohibited_content_and_filters(self):
        self.login(self.seller)
        response = self.client.post("/products/new", {
            "title": "出售考试答案", "category": "电子数码",
            "original_price": "100", "price": "50", "condition": "九成新",
            "trade_method": "面交", "campus": "中心校区",
            "location": "活动中心", "description": "违规内容",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "违禁或违规信息")

        product = self.make_product()
        self.assertEqual(self.client.get(f"/products/{product.id}").status_code, 200)
        self.client.post("/auth/logout")
        self.assertEqual(self.client.get(f"/products/{product.id}").status_code, 200)

        response = self.client.get("/products?category=电子数码&campus=中心校区&condition=九成新&min_price=100&max_price=130&keyword=键盘")
        self.assertContains(response, "九成新机械键盘")
        response = self.client.get("/products?min_price=130&max_price=200")
        self.assertNotContains(response, "九成新机械键盘")

    def test_pending_product_hidden_and_edit_resets_review(self):
        product = self.make_product(review_status="pending")
        self.assertEqual(self.client.get(f"/products/{product.id}").status_code, 404)

        self.login(self.seller)
        response = self.client.post(f"/products/{product.id}/edit", {
            "title": "审核后替换的商品标题", "category": "电子数码",
            "original_price": "299.00", "price": "120.00", "condition": "九成新",
            "trade_method": "面交", "campus": "中心校区",
            "location": "大学生活动中心", "description": "审核后替换的商品描述",
        })
        self.assertEqual(response.status_code, 302)
        product.refresh_from_db()
        self.assertEqual(product.review_status, "pending")
        self.client.post("/auth/logout")
        self.assertEqual(self.client.get(f"/products/{product.id}").status_code, 404)

    def test_product_idor_and_message_participants(self):
        product = self.make_product()
        self.login(self.other)
        self.assertIn(self.client.post(f"/products/{product.id}/edit", {}).status_code, (403, 404))
        response = self.client.post(f"/products/{product.id}/status", {"action": "off"})
        self.assertEqual(response.status_code, 403)

        self.login(self.seller)
        response = self.client.post(f"/products/{product.id}/messages", {
            "recipient_id": self.other.id, "content": "不应绕过参与者校验",
        })
        self.assertEqual(response.status_code, 403)

        self.login(self.buyer)
        response = self.client.post(f"/products/{product.id}/messages", {
            "content": "请问键盘还在吗？<script>alert(1)</script>", "is_price_inquiry": "1",
        })
        self.assertEqual(response.status_code, 302)

        self.login(self.seller)
        page = self.client.get(f"/products/{product.id}").content.decode()
        self.assertIn("请问键盘还在吗", page)
        self.assertNotIn("<script>alert(1)</script>", page)
        response = self.client.post(f"/products/{product.id}/messages", {
            "recipient_id": self.buyer.id, "content": "还在，可以当面验货",
        })
        self.assertEqual(response.status_code, 302)
        response = self.client.post(f"/products/{product.id}/messages", {
            "recipient_id": self.other.id, "content": "仍不能回复非参与者",
        })
        self.assertEqual(response.status_code, 403)

        self.login(self.buyer)
        page = self.client.get(f"/products/{product.id}").content.decode()
        self.assertIn("还在，可以当面验货", page)
        self.login(self.other)
        page = self.client.get(f"/products/{product.id}").content.decode()
        self.assertNotIn("请问键盘还在吗", page)
        self.assertEqual(Message.objects.filter(product=product).count(), 2)

    def test_order_dual_confirmation_duplicate_and_refund(self):
        product = self.make_product()
        self.login(self.buyer)
        response = self.client.post(f"/products/{product.id}/orders")
        order = Order.objects.get(product=product)
        self.assertRedirects(response, f"/orders/{order.id}")

        self.login(self.other)
        self.client.post(f"/products/{product.id}/orders")
        self.assertEqual(Order.objects.filter(product=product).count(), 1)
        self.assertEqual(self.client.get(f"/orders/{order.id}").status_code, 404)

        self.login(self.buyer)
        self.assertEqual(
            self.client.post(f"/orders/{order.id}/action", {"action": "accept"}).status_code, 403,
        )
        self.assertEqual(
            self.client.post(f"/orders/{order.id}/action", {"action": "handover"}).status_code, 403,
        )

        self.login(self.seller)
        self.client.post(f"/orders/{order.id}/action", {"action": "accept"})
        order.refresh_from_db()
        self.assertEqual(order.status, "pending_trade")

        self.login(self.buyer)
        response = self.client.post(f"/orders/{order.id}/action", {"action": "handover"})
        self.assertEqual(response.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, "pending_trade")
        self.assertTrue(order.buyer_confirmed)
        self.assertFalse(order.seller_confirmed)

        self.login(self.seller)
        self.client.post(f"/orders/{order.id}/action", {"action": "handover"})
        order.refresh_from_db()
        product.refresh_from_db()
        self.assertEqual(order.status, "completed")
        self.assertIsNotNone(order.completed_at)
        self.assertEqual(product.status, "sold")

        response = self.client.post(f"/orders/{order.id}/action", {
            "action": "refund", "note": "卖家不能自行退款",
        })
        self.assertEqual(response.status_code, 403)

        self.login(self.admin)
        response = self.client.post(f"/orders/{order.id}/action", {
            "action": "refund", "note": "平台核实商品与描述不符",
        })
        self.assertEqual(response.status_code, 302)
        order.refresh_from_db()
        product.refresh_from_db()
        self.assertEqual(order.status, "refunded")
        self.assertEqual(product.status, "off_shelf")

    def test_cancel_order_allows_another_buyer(self):
        product = self.make_product()
        self.login(self.buyer)
        self.client.post(f"/products/{product.id}/orders")
        order = Order.objects.get(product=product)
        self.client.post(f"/orders/{order.id}/action", {
            "action": "cancel", "note": "买家临时不需要了",
        })
        order.refresh_from_db()
        self.assertEqual(order.status, "cancelled")

        self.login(self.other)
        response = self.client.post(f"/products/{product.id}/orders")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Order.objects.filter(product=product).count(), 2)

    def test_banned_user_cannot_trade_or_report(self):
        product = self.make_product()
        self.login(self.buyer)
        self.client.post(f"/products/{product.id}/orders")
        order = Order.objects.get(product=product)
        self.buyer.status = "banned"
        self.buyer.save(update_fields=["status"])

        self.assertEqual(self.client.post(f"/products/{product.id}/messages", {
            "content": "封禁后留言",
        }).status_code, 403)
        self.assertEqual(self.client.post(f"/orders/{order.id}/action", {
            "action": "cancel", "note": "封禁后取消",
        }).status_code, 403)
        response = self.client.post(f"/manage/reports/new/product/{product.id}", {
            "report_type": "其他", "description": "封禁用户不应继续提交举报",
        })
        self.assertEqual(response.status_code, 403)
