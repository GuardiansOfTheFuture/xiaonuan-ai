# 小暖 AI 伴侣

基于 LangGraph、FastAPI 和独立 Android 客户端的对话应用，支持角色隔离的跨会话偏好、文档检索重排和工具调用。

提交示例、测试或演示时，请使用空白内容或虚构的通用数据。请勿提交私人对话、未公开的研究内容、真实用户记录或本地存储。

## Android 与服务端

在 Android 8 及以上安装测试 APK。仅离线体验不需要账号，退出预览清空临时记忆。在线注册与登录需要在手机填写受信任的 HTTPS 服务根地址，应用使用 /api/v1/mobile/ 与 /ws/v1/gf/chat。服务端同时提供 /admin/ 管理后台，管理员凭据仅从环境配置，用户注册不能产生管理员。移动端与旧微信身份完全分开，不按昵称自动迁移。

新建实例先复制 .env.example 到 .env，设置独立的 MYSQL_PASSWORD、MYSQL_ROOT_PASSWORD、ADMIN_PASSWORD 和 DASHSCOPE_API_KEY，再执行 docker compose up -d --build。反向代理将 HTTPS 与 WebSocket 转发到本机 127.0.0.1:8088。建议限制管理端来源，仅对应用开放必要路径。已有数据卷不会重新运行初始化脚本，先备份，使用现有库账号或创建同库授权的 xiaonuan 用户。从 0.1 升级时先备份，执行 sql/005_auto_memory.sql，再更新服务端和 APK。更早版本按下文补齐缺失的迁移。不要删除现有数据卷。请核对原反向代理端口。

Android 源码使用本地 HTML、CSS、JS，原生容器禁用文件读取、外部跳转和明文网络，没有 JS 原生桥。服务地址保存在本机，令牌仅驻留内存。构建使用 Linux、JDK 21、Python 3、Android SDK 平台 35 和 Build Tools 35.0.0。在项目根目录设置 ANDROID_HOME 后执行 bash android/build.sh。默认生成临时测试密钥，重新打包不能覆盖不同签名。正式发布用自己的 KEYSTORE 和 STOREPASS，长期保管签名。不要将密钥写入仓库。

认证使用 Argon2id，服务端撤销退出令牌。Redis 用于多进程共享会话和限流。管理员账号有权限查看对话记录，部署前应公开告知用户并控制管理权限。移动版目前只展示文字，不含语音播放器、推送、找回密码或微信数据自动导入。

### 0.5 最近对话

- **对话**是首页。新账号可以从四个人像选人，有记录的账号按最近消息排序。点开角色直接续聊。右上角可查找当前消息、打开历史、新建对话或暂停记忆。只看旧记录不改变首页摘要。草稿只保留到本次登录结束。
- **话题**支持分类、搜索和收藏。在线选题只填入草稿，由用户确认发送。离线体验仅播放示例。**我的**集中管理角色记忆、收藏和浅色、深色、跟随系统三种外观。
- **管理端**使用同一组头像，允许折叠侧栏、整行打开记录、在详情内查找消息与文档分块。上传、移除、账号停用和修改配置仍需管理员身份。
- **服务端**新增 `GET /api/v1/mobile/inbox`，只为当前账号的每个活跃角色返回最近的非空对话。旧服务未实现此接口时，手机端仍可按角色查历史。消息时间按数据库的固定时区附加偏移，再由手机按本地时间显示。MySQL 生产实例请沿用原来的固定时区。新建实例的角色简介和默认对话风格同步调整。既有库的人设字段不自动改写。
- **从 0.4 升级**无需新建表或重跑种子脚本。要在重登后自动续聊，请同时更新后端。测试包 `com.xiaonuan.companion.preview05` 与 0.4 可并存，旧包的本地收藏和地址不会跨包迁移。正式包继续使用原包名和自有签名。

UI 测试在 Python 3.11 及以上运行。安装项目依赖、`aiosqlite` 和 `playwright>=1.48`，执行 `python -m playwright install chromium`。已有 Chromium 时可设置 `CHROMIUM_PATH`，指定 APK 解包后的 `assets` 绝对路径可使用 `APK_ASSETS`。

```bash
python -m unittest tests.mobile_runtime tests.android_ui tests.admin_ui -v
```

界面测试使用本地 FastAPI、临时 SQLite 和模拟模型及向量服务，所有演示记录为虚构样例。验收范围详见 [DESIGN.md](DESIGN.md)。

### 0.4 发现、聊天、收藏与我的（归档）

- **发现**提供九张原创插画话题卡。可按分类、伙伴或关键词筛选。点开卡片后能选择四位伙伴之一。在线模式会把话题接到该伙伴的草稿后面，等你编辑并确认发送。
- **聊天**按伙伴展示本次登录的消息预览与未发草稿。进入在线聊天后可打开历史对话。**我的**按伙伴管理记忆，支持查原话、纠正、暂停与忘记。多条记忆可搜索。
- **收藏**在本机按服务地址和账号隔离，仅保存话题编号。登录页的「离线体验」使用预设对话，退出体验会清空临时聊天、收藏和示例记忆。
- 0.4 测试包使用独立包名 `com.xiaonuan.companion.preview04b`，可与 0.3 并存。从 0.3 升级无需新增数据库迁移。正式包请沿用自己的密钥。
- 管理端支持在当前对话和可见文档中查找。现有管理员权限要求不变。

运行界面测试时，在项目依赖之外安装 Playwright、Chromium 和 aiosqlite，执行 `python -m unittest tests.mobile_runtime tests.android_ui -v`。可用 `CHROMIUM_PATH` 指定浏览器，`APK_ASSETS` 指定从 APK 解出的 assets 目录。测试采用临时 SQLite 库和预设模型回复。

### 0.3 聊天与记忆（归档）

测试 APK 使用独立包名，可与 0.1、0.2 并存。登录页的「离线体验」提供三组固定对话，可以切换伙伴、查看原话、暂停、纠正或忘记。示例不请求模型，退出体验后清空。在线聊天在本次登录内为每位伙伴保留草稿。从记忆页返回可以继续输入。遇到断线时，请先核对历史对话再决定是否重发。

从 0.2 升级请同步更新服务端和 APK，无需新增数据库迁移。自动记忆的「查看原话」按需请求 `GET /api/v1/mobile/{role}/memory-source/{key}`，只返回当前账号、当前角色、当前记忆对应的用户原话。纠正或忘记后，旧来源入口失效。历史对话默认用首条消息开头区分同名会话。

### 自动记忆

登录后默认开启。人在聊天中自然表达，系统从本轮用户原话里抽取称呼、回复习惯、研究方向等 13 类信息，每轮最多三项。服务端校验原文、主题、置信度和消息归属，回复保存成功后才尝试写入，并在提交成功后提示「记忆已更新」。不批量扫描旧聊天。模型可能漏记或误判，敏感信息过滤也有局限，请避免发送秘密。处理对话和偏好会使用服务端配置的模型服务。

按账号和角色分别存储。每个角色最多 32 项（包括既有偏好），每轮最多取 4 项、合计 480 个字符。有明确改口时才能替换已有值。用户可在记忆页纠正或忘记，也可在聊天页暂停当前角色的自动读取与记录。暂停设置保存在服务端。忘记不清空聊天记录，原会话的短期上下文仍可能包含已忘记的内容。

本地测试安装 requirements.txt 和 aiosqlite 后执行 `python -m unittest tests.mobile_runtime`。使用 Python 3.11 及以上，另装 Playwright 与 Chromium 后可执行 `python -m unittest tests.android_ui`。可将 `APK_ASSETS` 指向 APK 解压出的 assets 绝对路径。测试使用内存数据库和模拟模型回复。完整在线验收还需要真实 MySQL、模型服务和手机。

## 功能

- **四个角色**　清禾、若琳、小糖和辣辣，各自保留独立记忆
- **情感感知**: 识别用户情绪（开心/难过/生气/焦虑）+ 意图（倾诉/求助/闲聊）
- **语音合成**: CosyVoice 实时 TTS，LLM 智能判断是否出声
- **RAG 知识库**: 文档上传 → 自动分块 → ChromaDB → 对话中自然引用
- **对话记忆**: MySQL 持久化，历史对话可回溯
- **管理后台**: 仪表盘 / 知识库管理 / 用户管理 / 对话记录 / 系统配置

## 技术栈

```
后端:    Python FastAPI + LangChain + LangGraph
LLM:     阿里云百炼 (qwen-plus)
TTS:     百炼 CosyVoice (cosyvoice-v3-flash)
向量库:   ChromaDB
数据库:   MySQL 8.0
前端:    Android WebView 本地界面和 Web 管理后台
部署:    Docker Compose
```

## 项目结构

```
├── backend/
│   ├── agents/          LangGraph Agent 节点
│   ├── api/routes/      REST + WebSocket
│   ├── core/            LLM / Embedding / Vector Store
│   ├── db/              数据库连接
│   ├── models/          ORM 实体
│   ├── services/        业务服务
│   └── utils/           工具
├── android/             Android 客户端与构建脚本
├── mini-program/        已停止迭代的历史客户端
├── admin/               管理后台前端
├── sql/                 建表脚本
└── docker-compose.yml   容器编排
```

## 快速启动

```bash
# 1. 安装依赖
uv sync

# 2. 配置 .env
cp .env.example .env
# 编辑 .env 填入 DASHSCOPE_API_KEY，设置 MYSQL_DATABASE=ai_girlfriend 及数据库连接信息
# Android 无需微信配置。部署时设置 ADMIN_PASSWORD 并关闭 DEBUG

# 3. MySQL 建库
mysql -u root -p < sql/init.sql

# 4. 启动
uv run uvicorn backend.main:app --reload --port 8000

# 5. 打开管理后台
# http://localhost:8000/admin/
# 管理员口令在 .env 的 ADMIN_PASSWORD 设置；开发模式未设置时可用默认口令登录并会提醒改密，
# 生产模式（DEBUG=false）未设置将拒绝登录
```

## Docker 部署

```bash
# 先在 .env 填入服务端密码和模型密钥，参见 Android 与服务端一节
docker compose up -d --build
```

## 消息、偏好与检索

Android 在线聊天使用经过身份验证的 WebSocket。服务端核对用户、会话与角色，通过 LangGraph 编排感知、记忆、人设和检索。短期上下文来自当前会话最近的服务端消息。匿名 HTTP 对话无法读写长期记忆。保留旧客户端显式偏好命令供兼容，Android 正常使用无需任何指令。

### 一分钟试用

| 操作 | 检查结果 |
|---|---|
| 和清禾说「以后叫我阿远，我的兴趣爱好是陶艺」 | 抽取成功后显示「已记住」，点开可查看称呼和兴趣爱好 |
| 新建清禾对话，询问自己的兴趣爱好 | 可以调用已保存的兴趣爱好 |
| 告诉清禾「以后叫我小远」 | 更新成功后称呼只保留小远 |
| 切换到小糖，查看记忆 | 看不到清禾的条目 |
| 回到清禾，选择「忘记」后新建对话 | 不再从长期记忆取出该条目 |

新库直接使用 `sql/init.sql`。已有库先备份，按顺序各执行一次下列脚本，库名与 `MYSQL_DATABASE` 保持一致。第二个脚本为 OpenID 增加区分大小写的唯一约束。若已有完全相同的非空 OpenID，请先核对账号归属，脚本遇到重复值会报错，不会合并或删除用户。

```bash
mysql -u root -p ai_girlfriend < sql/002_chat_preference.sql
mysql -u root -p ai_girlfriend < sql/003_unique_openid.sql
mysql -u root -p ai_girlfriend < sql/004_mobile.sql
mysql -u root -p ai_girlfriend < sql/005_auto_memory.sql
```

### 候选重排与回归测试

Chroma 返回最多 12 个片段。先按文本去重，在候选内用中文二元词和英文词计算 BM25 排名，再用倒数排名融合（RRF）合并向量与词项排序。上限为 3 个片段、合计 2400 字符，含文件名和分块编号。未召回的内容无法通过这一步找回。

从仓库根目录运行，无需模型密钥。Python 单元测试使用 SQLite 和模拟模型，小程序测试使用 Node.js 22 和模拟微信接口。GitHub Actions 还会启动独立的 MySQL 8.0，验证并发首次登录、账号与角色隔离及 36 次并发写入下的 32 条上限。[HTTP 和 WebSocket 集成测试](tests/chat_mysql_api.py)用两次模拟微信登录和两条独立连接验证偏好延续、遗忘与历史归属。真实微信登录、在线模型和语音调用需另行联调。

```bash
python -m unittest discover -s tests -v
node --test tests/mini_program.test.mjs
python -m eval.compare
# 使用自己的已标注候选列表
python -m eval.compare path/to/cases.json
```

[回放样例](eval/retrieval_cases.json)包含 12 条人工排列的候选列表。每项有查询、相关片段 ID 和按原始顺序排列的候选 ID 与文本。回放输出 Hit@1、Hit@3、MRR@3 和排名退步的样本编号。第 5、11 条展示了词面重合造成的误排。示例用于回归检查，不能据此推断实际向量召回、端到端正确率或线上延迟。

## 共享登录、限流与模型费用

Docker Compose 在内网启动 Redis 7，存储有期限的登录会话和限流计数。长期偏好、聊天历史仍保存在 MySQL。Redis 重启后需重新登录。切换版本时也请重新登录。

| 环境变量 | 配置方式 |
|---|---|
| REDIS_URL | Compose 默认连接内部 Redis。单机开发不配置时使用进程内会话，最多一万条 |
| SESSION_TTL_SECONDS | 登录凭证有效期，默认 86400 秒 |
| CHAT_PER_MINUTE | Compose 默认 30，独立开发默认 0 关闭。启用时必须配置 Redis |
| LLM_PRICE_MODEL | 需要估价的模型名，须与调用配置一致 |
| LLM_INPUT_CNY_PER_MILLION | 每百万输入 Token 单价，单位元 |
| LLM_OUTPUT_CNY_PER_MILLION | 每百万输出 Token 单价，单位元 |

使用 uv 单独启动且要接入 Redis 时执行 `uv run --with 'redis>=5,<7' uvicorn backend.main:app`。将计价变量导出到进程环境或通过 Compose 传入。未经授权的外网不得连接 Redis。

WebSocket 按账号共享额度，重新登录和切换角色均不重置，偏好命令也计入请求。已登录 HTTP 聊天和流式接口按客户端地址共用额度，部署代理时应正确配置可信代理。Redis 原子计数窗口从首次请求起持续 60 秒。超额返回 429，已配置 Redis 但服务故障时返回 503。

ReAct 流式回复直接转发模型分片，避免生成完整答案后再额外请求一次。每次经 ChatTongyi 工厂完成的对话模型调用输出一条 llm_usage 日志。缺少用量、价格或模型不匹配时费用为 unknown。普通输入和输出费用只作估算，未包含语音、向量化、工具费用与折扣。

[会话和工具调用测试](tests/chat_runtime.py)使用真实 Redis 与 LangChain 消息对象，模拟模型输出。若需联调真实模型，在配置好测试数据库和模型密钥的本地服务上设置 ALLOW_LIVE_MODEL=1，执行 `python3 -m eval.live_chat`。默认端口 8000，可用 CHAT_PORT 指定。该命令发送一条对话，可能产生多次模型费用。检查输出分片及服务端 llm_usage，结合供应商记录确认实际用量。此检查不涉及微信授权。

## License

MIT

## 管理后台与小程序更新

通过 FastAPI 的 /admin/ 打开管理后台。静态页面与 /api/v1/admin/ 使用同一域名，反向代理部署时请同时转发两者。升级后请重新登录。管理会话保存在当前浏览器标签页和签发它的服务进程中，8 小时过期，单进程最多 256 个会话。多进程部署仍需配置会话粘性或共享存储。退出会撤销当前令牌。

知识库、用户和对话列表分别支持文件名、昵称、标题搜索。后台统计仅分批读取向量库元数据，查看文档时按文档 ID 读取正文。移除操作只删除向量索引，原始文件仍保留在上传目录。上传大小上限由 MAX_UPLOAD_SIZE_MB 控制。系统配置页面修改的是配置表，服务是否读取该值取决于具体模块。

小程序聊天页的记忆快捷键只填入命令，检查后再发送。关闭历史面板会返回原会话。若中途断线，请先检查历史再决定是否重试。

离线检查可运行 python -m unittest discover -s tests 和 node --test tests/mini_program.test.mjs。

### 已下线角色的数据迁移

新库直接使用 sql/seed.sql。旧库先核对数据库和音频目录，备份并停写。
在项目根目录运行 `python -m backend.retire_role` 预览各表行数，
加 `--apply` 才会提交删除并清除 data/audio 内无其他消息引用的本地语音。
对象存储、外部语音平台和备份需单独处理。
