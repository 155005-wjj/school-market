from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from lostfound.models import Claim, Item, ItemEvent
from market.models import Order, OrderEvent, Product

DEMO_NOTE = "（演示数据）"


class Command(BaseCommand):
    help = "创建幂等的演示数据；演示账号使用不可用密码，不能登录。"

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="数据库已有用户时仍然尝试创建")

    def handle(self, *args, **options):
        if User.objects.exists() and not options["force"]:
            self.stdout.write(self.style.WARNING("数据库已有用户，跳过演示数据。"))
            return

        now = timezone.now()
        owner = self._user("20260001", "林同学", "13800000001")
        seller = self._user("20260002", "陈同学", "13800000002")
        buyer = self._user("20260003", "周同学", "13800000003")

        items = [
            ("found", "校园卡（张同学）", "证件卡片", "waiting", "approved", "中心校区", "图书馆", "二层", "借阅台", "卡面姓名为张同学，请描述学号后四位认领"),
            ("lost", "黑色雨伞", "生活用品", "searching", "approved", "东校区", "第二教学楼", "一层", "大厅伞架", "黑色长柄雨伞，伞柄有磨损，丢失时挂在伞架"),
            ("found", "蓝牙耳机充电盒", "电子数码", "claimed", "approved", "中心校区", "体育馆", "一层", "器材室", "白色充电盒，盒盖内侧有姓名缩写贴纸"),
            ("lost", "高等数学教材", "书籍资料", "closed", "approved", "西校区", "第三教学楼", "三层", "自习室", "书内有大量课堂笔记，封面有折角"),
        ]
        created_items = []
        for index, row in enumerate(items):
            kind, title, category, status, review, campus, building, floor, detail, description = row
            item = Item.objects.create(
                owner=owner,
                kind=kind,
                title=title,
                category=category,
                event_time=now - timedelta(days=index + 1, hours=2),
                campus=campus,
                building=building,
                floor=floor,
                location_detail=detail,
                description=description,
                brand_model="演示品牌" if index % 2 == 0 else "",
                color="黑色" if index == 1 else "白色",
                contact_name=owner.name,
                contact=owner.phone,
                storage_location="图书馆一楼服务台" if kind == "found" else "",
                status=status,
                review_status=review,
            )
            initial = "searching" if kind == "lost" else "waiting"
            ItemEvent.objects.create(
                item=item, operator=owner, from_status="", to_status=initial,
                note=f"发布信息{DEMO_NOTE}",
            )
            if status != initial:
                ItemEvent.objects.create(
                    item=item, operator=owner, from_status=initial, to_status=status,
                    note=("双方确认交接" if status == "claimed" else "发布人关闭") + DEMO_NOTE,
                )
            created_items.append(item)

        claimed_item = created_items[2]
        claim = Claim.objects.create(
            item=claimed_item,
            applicant=buyer,
            evidence="充电盒内侧贴纸为本人姓名缩写，可提供购买订单记录。",
            status="approved",
            reviewed_by=owner,
            reviewed_at=now - timedelta(days=1),
            handover_note="演示交接：体育馆一层器材室",
            handover_at=now - timedelta(days=1),
        )
        ItemEvent.objects.create(
            item=claimed_item, claim=claim, operator=owner,
            from_status="reviewing", to_status="claimed", note=f"认领通过{DEMO_NOTE}",
        )

        products = [
            ("九成新高等数学教材", "教材书籍", "45.00", "18.00", "九成新", "中心校区", "图书馆门口", "仅翻阅，少量笔记，配套习题册"),
            ("宿舍用台灯", "生活用品", "89.00", "35.00", "八成新", "中心校区", "三号宿舍楼下", "三档亮度，插电款，功能正常"),
            ("机械键盘", "电子数码", "299.00", "120.00", "九成新", "中心校区", "大学生活动中心", "青轴，使用半年，附数据线"),
            ("运动外套", "衣物配饰", "199.00", "15.00", "七成新及以下", "中心校区", "操场看台", "校运会纪念款，M 码，袖口轻微磨损"),
        ]
        created_products = []
        for title, category, original, price, condition, campus, location, description in products:
            product = Product.objects.create(
                seller=seller,
                title=title,
                category=category,
                original_price=Decimal(original),
                price=Decimal(price),
                condition=condition,
                trade_method="面交",
                campus=campus,
                location=location,
                description=description,
                status="on_sale",
                review_status="approved",
            )
            created_products.append(product)

        completed_product = created_products[3]
        completed_product.status = "sold"
        completed_product.save(update_fields=["status"])
        completed_at = now - timedelta(hours=5)
        order = Order.objects.create(
            product=completed_product,
            seller=seller,
            buyer=buyer,
            amount=completed_product.price,
            trade_location=completed_product.location,
            status="completed",
            seller_confirmed=True,
            buyer_confirmed=True,
            completed_at=completed_at,
        )
        OrderEvent.objects.create(
            order=order, operator=buyer, from_status="", to_status="pending_confirm",
            note=f"买家提交订单{DEMO_NOTE}", created_at=completed_at - timedelta(hours=1),
        )
        OrderEvent.objects.create(
            order=order, operator=seller, from_status="pending_confirm", to_status="pending_trade",
            note=f"卖家确认可售{DEMO_NOTE}", created_at=completed_at - timedelta(minutes=40),
        )
        OrderEvent.objects.create(
            order=order, operator=buyer, from_status="pending_trade", to_status="pending_trade",
            note=f"买家确认交接{DEMO_NOTE}", created_at=completed_at - timedelta(minutes=10),
        )
        OrderEvent.objects.create(
            order=order, operator=seller, from_status="pending_trade", to_status="completed",
            note=f"卖家确认交接，订单自动成交{DEMO_NOTE}", created_at=completed_at,
        )

        self.stdout.write(self.style.SUCCESS(
            "演示数据已创建：3 个用户、4 条招领信息、4 件商品、1 条成交订单。"
            "演示账号使用不可用密码，不能登录。"
        ))

    def _user(self, student_no, name, phone):
        user = User.objects.create(username=student_no, name=name, phone=phone)
        user.set_unusable_password()
        user.last_seen = timezone.now() - timedelta(minutes=30)
        user.save()
        return user
