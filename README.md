# 校园失物招领与二手交易平台

基于 **Python 3.11、Django 5.2、SQLite、Django 模板、原生 HTML/CSS/JavaScript** 的校园服务系统。项目为标准 Django 工程，入口为 `manage.py`，可直接在 PyCharm 中打开运行，无需 Node.js 或额外数据库服务。

## 1. 已实现功能

### 失物招领
- 丢失/拾取信息发布与编辑，记录类别、时间、校区、楼栋、楼层、详细地点、特征、品牌、颜色、联系人和暂存位置。
- 每条信息最多 6 张 JPG、PNG、WEBP 图片；服务端检查真实图片格式并重新编码后再落盘。
- 类型、类别、校区、关键词、日期组合筛选，以及最新、最早、事件时间排序。
- 根据文本相似度、类别和校区生成可能匹配推荐。
- 认领申请、发布人审批、拒绝后重新申请、交接时间与地点留痕。
- 主动关闭、确认找回、完整状态事件记录；公开联系方式脱敏，交接详情仅相关人员可见。

### 二手交易
- 商品发布与编辑，记录标题、类别、原价、售价、成色、交易方式、校区、地点和描述。
- 每件商品最多 9 张图片，违禁关键词检查，审核通过后才公开展示。
- 类别、校区、成色、关键词、价格、日期组合筛选，以及时间和价格排序。
- 商品上下架、站内询价与留言，非沟通参与者不能查看或伪造回复。
- 订单流程：买家下单 → 卖家确认 → 待交易 → 买卖双方分别确认交接 → 自动成交并下架。
- 进行中订单唯一约束、取消原因与责任方记录、管理员退款裁定、完整订单事件留痕。

### 用户与管理后台
- 注册、登录、退出、首次管理员初始化；无默认管理员密码。
- 个人中心集中展示我的发布、认领、订单、举报和通知。
- 发布审核、举报受理/保留/驳回/下架/封禁、用户警告/限制发布/封禁/解封。
- 管理员查看全部订单并处理成交退款。
- 统计看板：发布量、认领率、成交量、成交额、活跃用户、近 7 日趋势和类别表现。

## 2. 项目结构

```text
manage.py                  Django 命令行入口（runserver / migrate / test / seed_demo）
config/
  settings.py              项目配置、数据库、会话与上传安全参数
  urls.py                  总路由，后台为 /manage/，Django 原生后台为 /django-admin/
  wsgi.py / asgi.py        部署入口
core/
  constants.py             校区、类别、成色、交易方式、举报类型、违禁词
  decorators.py            admin_required / not_banned_required / can_publish_required
  images.py                图片真实格式校验与重新编码
  middleware.py            最近活动时间中间件
  views.py                 首页与 400/403/404 错误页
  context.py / templatetags/  模板全局变量与状态标签、脱敏、金额格式化
  management/commands/seed_demo.py  幂等演示数据
accounts/                  自定义用户模型、注册登录、个人中心、通知
lostfound/                 招领信息、图片、认领申请、状态事件
market/                    商品、图片、订单、订单事件、站内留言
moderation/                审核、举报、用户管理、订单管理、数据看板
templates/                 全部页面模板
static/                    页面样式与交互脚本
tests/                     业务、权限、安全及异常输入回归测试
instance/                  运行时数据库、上传图片和随机密钥（不纳入源码交付）
docs/                      数据库设计、测试与安全审查、演示步骤
```

## 3. Windows 快速启动

在本项目根目录执行：

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

浏览器访问：<http://127.0.0.1:8000>。

首次部署时：

1. 打开 <http://127.0.0.1:8000/auth/setup> 创建首位管理员。
2. 退出管理员账号，分别注册卖家/发布人和买家/认领人账号。
3. 普通用户发布信息后，由管理员在“管理后台 → 发布审核”中审核。
4. 商品审核通过后，另一账号即可留言、下单；卖家确认后，双方分别确认交接。

`seed_demo` 会写入 3 个演示用户、4 条招领信息、4 件商品和 1 条成交订单。**演示用户使用不可用密码，不能作为登录账号使用**；请通过注册页面创建自己的体验账号。该命令幂等：数据库已有用户时直接跳过，可加 `--force` 强制补写。

## 4. 在 PyCharm 中运行

1. 使用 PyCharm 打开本项目根目录。
2. 打开“设置 → 项目 → Python 解释器”，选择“现有解释器”。
3. 指定项目内 `.venv\Scripts\python.exe`，确认版本为 Python 3.11。
4. 打开“运行/调试配置”，新增 **Django Server**，或直接新增 Python 配置：
   - Script path：`manage.py`
   - Parameters：`runserver 127.0.0.1:8000`
   - Working directory：项目根目录
5. 运行后控制台出现 `Starting development server at http://127.0.0.1:8000/` 即可访问。

首次拉取代码后先执行一次 `manage.py migrate`。项目不需要把解释器文件复制到其他位置，也不依赖全局 Python 包。

## 5. 配置与数据

运行数据默认位于 `instance/`：

- `campus.sqlite3`：业务数据库。
- `media/`：重新编码后的用户图片。
- `secret_key`：首次运行生成的随机会话密钥。

可使用以下环境变量：

| 变量 | 用途 |
| --- | --- |
| `CAMPUS_SECRET_KEY` | 显式指定会话签名密钥；未设置时使用 `instance/secret_key` |
| `CAMPUS_DEBUG` | `1` 开启调试（默认，便于本地加载静态文件与图片），正式部署必须设为 `0` |
| `CAMPUS_HTTPS=1` | 在已经启用 HTTPS 的部署中给会话 Cookie 增加 `Secure` |
| `CAMPUS_DB` | 自定义 SQLite 数据库路径 |
| `CAMPUS_MEDIA_ROOT` | 自定义上传图片目录 |
| `CAMPUS_ALLOWED_HOSTS` | 追加允许访问的域名，逗号分隔 |

PowerShell 示例：

```powershell
$env:CAMPUS_DEBUG = "0"
$env:CAMPUS_SECRET_KEY = "<长度不少于 50 的随机字符串>"
.\.venv\Scripts\python.exe manage.py runserver
```

停止服务后可直接备份整个 `instance/` 文件夹。如需清空并重新初始化，先停止服务并备份，再移除 `instance/`，然后重新执行 `migrate` 与 `seed_demo`。

## 6. 测试与安全检查

安装开发依赖并执行：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe manage.py test tests
.\.venv\Scripts\python.exe -m bandit -r accounts core lostfound market moderation config manage.py -q
.\.venv\Scripts\python.exe -m pip_audit -r requirements-dev.txt
```

详细结果见 `docs/测试与安全审查.md`。Bandit 对参数化动态查询的静态片段拼接仍会给出提示，人工逐条复核结论和原因已记录在该文档中。

## 7. 部署说明

`manage.py runserver` 只适合课程验收、本机演示和局域网测试。正式公网部署应使用 WSGI 服务器（如 gunicorn、waitress）配合反向代理与 HTTPS，并设置：

- `CAMPUS_DEBUG=0`、强随机的 `CAMPUS_SECRET_KEY`、`CAMPUS_HTTPS=1`；
- 将 `ALLOWED_HOSTS` 配置为真实域名；
- 由反向代理托管 `static/` 与 `instance/media/`，不要依赖开发服务器。

本项目实现的是线下交易流程与平台退款状态裁定，不接入真实支付、物流或短信服务。
