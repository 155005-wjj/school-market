CAMPUSES = ("中心校区", "东校区", "西校区", "南校区")
ITEM_CATEGORIES = ("证件卡片", "电子数码", "书籍资料", "衣物配饰", "生活用品", "体育用品", "其他")
PRODUCT_CATEGORIES = ("教材书籍", "电子数码", "生活用品", "衣物配饰", "体育用品", "其他")
CONDITIONS = ("全新", "九成新", "八成新", "七成新及以下")
TRADE_METHODS = ("面交", "邮寄", "面交或邮寄")
REPORT_TYPES = ("虚假信息", "违禁物品", "欺诈", "骚扰", "其他")

PROHIBITED_KEYWORDS = (
    "枪支", "弹药", "管制刀具", "毒品", "迷药", "爆炸物", "烟花爆竹",
    "假证", "假币", "考试答案", "代考", "作弊器", "窃听器", "银行卡买卖",
)

STATUS_LABELS = {
    "active": "正常", "restricted": "限制发布", "banned": "已封禁",
    "searching": "寻人中", "waiting": "待认领", "reviewing": "待审核",
    "claimed": "已认领", "found": "已找回", "closed": "已关闭",
    "pending": "待审核", "approved": "已通过", "rejected": "已驳回",
    "on_sale": "在售", "off_shelf": "已下架", "sold": "已成交",
    "pending_confirm": "待确认", "pending_trade": "待交易",
    "completed": "已成交", "cancelled": "已取消", "refunded": "已退款",
    "submitted": "待受理", "resolved": "已处置",
    "unread": "未读", "read": "已读", "sent": "已发送", "recorded": "已记录",
    "lost": "丢失物品", "found_item": "拾取物品", "user": "普通用户", "admin": "管理员",
}

BADGE_CLASSES = {
    "approved": "badge-success", "completed": "badge-success", "active": "badge-success",
    "claimed": "badge-success", "found": "badge-success", "on_sale": "badge-success",
    "resolved": "badge-success", "read": "badge-success",
    "pending": "badge-warning", "waiting": "badge-warning", "reviewing": "badge-warning",
    "pending_confirm": "badge-warning", "pending_trade": "badge-warning",
    "submitted": "badge-warning", "restricted": "badge-warning", "unread": "badge-warning",
    "rejected": "badge-danger", "banned": "badge-danger", "closed": "badge-danger",
    "cancelled": "badge-danger", "refunded": "badge-danger", "off_shelf": "badge",
    "sold": "badge",
}
