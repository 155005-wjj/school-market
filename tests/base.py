from django.test import TestCase
from django.utils import timezone

from accounts.models import User

PASSWORD = "CampusPass2026"


class CampusTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            username="20260001", password=PASSWORD, name="拾物发布人", phone="13800000001",
        )
        cls.seller = User.objects.create_user(
            username="20260002", password=PASSWORD, name="商品卖家", phone="13800000002",
        )
        cls.buyer = User.objects.create_user(
            username="20260003", password=PASSWORD, name="普通买家", phone="13800000003",
        )
        cls.other = User.objects.create_user(
            username="20260004", password=PASSWORD, name="其他同学", phone="13800000004",
        )
        cls.admin = User.objects.create_user(
            username="20260005", password=PASSWORD, name="平台管理员", phone="13800000005",
            role="admin", is_staff=True,
        )

    def login(self, user):
        self.client.force_login(user)

    def make_item(self, owner=None, **overrides):
        from lostfound.models import Item

        data = {
            "owner": owner or self.owner,
            "kind": "found",
            "title": "蓝色保温杯",
            "category": "生活用品",
            "event_time": timezone.now(),
            "campus": "中心校区",
            "building": "图书馆",
            "floor": "三层",
            "location_detail": "阅览区服务台",
            "description": "杯身有蓝色横纹，底部贴着姓名缩写",
            "brand_model": "示例品牌 500ml",
            "color": "蓝色",
            "contact_name": "联系人",
            "contact": "13812345678",
            "storage_location": "图书馆一楼服务台",
            "status": "waiting",
            "review_status": "approved",
        }
        data.update(overrides)
        return Item.objects.create(**data)

    def make_product(self, seller=None, **overrides):
        from market.models import Product

        data = {
            "seller": seller or self.seller,
            "title": "九成新机械键盘",
            "category": "电子数码",
            "original_price": "299.00",
            "price": "120.00",
            "condition": "九成新",
            "trade_method": "面交",
            "campus": "中心校区",
            "location": "大学生活动中心",
            "description": "使用半年，按键正常，附带数据线",
            "status": "on_sale",
            "review_status": "approved",
        }
        data.update(overrides)
        return Product.objects.create(**data)
