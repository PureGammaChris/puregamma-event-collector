# PureGamma RSS & Event Collector

一个轻量 Docker RSSHub → RSS/Atom → Python 标准库采集器 → SQLite WAL → Telegram Bot 的部署包。
针对 4 vCPU / 8 GiB / 20 GiB 的 Instabox 进行上限规划；不带浏览器渲染、Redis、AI、交易执行接口。

> **Linux 安装包** · [下载 0.1.0-rc.3](https://github.com/PureGammaChris/puregamma-event-collector/releases/tag/v0.1.0-rc.3) · [安装与升级指南](INSTALL.md)
>
> 选择 TAR.GZ 或 ZIP，下载同页的 `SHA256SUMS` 并校验。两个包都提供 Docker Compose 安装入口 `sh scripts/deploy.sh`。升级前请备份数据库和配置，保留已有邮件服务的 Compose 设置。

## 0.1.0-rc.3 更新

- 首次抓取为空的订阅源会等待首批有效条目再建立基线。支持 RSS 1.0 的命名空间，中文关键词紧邻其他汉字时也能识别。
- 重试投递前检查新闻时效。SMTP 服务器已收下邮件时，断开连接失败不会触发重复投递。
- [行情简报](market/README.md#研判时效和核对)按研判生成时间判断是否过期。核对结果只采用目标整点收盘价，缺失数据不计作预测失败。
- 保留 RC2 的部署检查。如果采集器的 `/status` 连续 6 次探测失败，脚本会打印容器日志并返回非零退出码。可用 `sh scripts/check.sh` 复查。

[架构和时序图](market/FLOW.md) · [行情简报设计](market/DESIGN.md)

## 默认信息源（6 个可用 RSS + 1 个待授权群组）

- `aggrnews`: `@AggrNewswire`，RSSHub；1 分钟
- `watcherguru`: `@WatcherGuru` 官方资讯频道，RSSHub；1 分钟
- `watcherguru_chat`: `@WatcherGuruChat` 群聊读取必须由你的 Telegram 用户帐号通过 MTProto 授权；未授权默认禁用，授权后 1 分钟拉取私有 RSS bridge
- `fed_monetary`: 美联储货币政策官方 RSS；1 分钟
- `fed_all`: 美联储全部官方新闻；5 分钟
- `sec_press`: SEC 新闻稿官方 RSS；5 分钟
- `rsshub_releases`: RSSHub 项目发布；30 分钟

`WatcherGuruChat` 是讨论群组：先前 RSSHub 路由已知返回 503。V3 需要用户本人在 InstaBox 上授权一次 Telegram 会话才能启用真实群聊采集。见本文末尾“V3 更新”。

## 部署到确认身份的 Instabox SSH 服务器

1. 在本地用自己的 SSH 客户端登录目标 VM，首次连接时核对主机指纹。以下命令在 **VM 终端**运行。首次安装可以直接克隆公开仓库：

   ```sh
   git clone --branch release/v0.1.0-rc.3 https://github.com/PureGammaChris/puregamma-event-collector.git
   cd puregamma-event-collector
   ```

   使用 GitHub 源码 ZIP/TAR 时，将其传到 VM 后解压，进入包含 `compose.yaml` 和 `scripts/` 的目录。旧部署请先备份并保留当前部署目录中的配置、数据库和凭据。

2. 先检查磁盘和已有容器：

   ```bash
   docker ps --format 'table {{.Names}}\t{{.Status}}'
   df -h /
   free -h
   ```

3. 请先在 BotFather `/revoke` **轮换曾粘贴进聊天的旧 Bot Token**；新的 Token 仅在服务器交互式输入，不写入仓库或压缩包。若项目根目录还没有 `.env`，用 `install -m 600 .env.example .env` 创建，再将 `TELEGRAM_CHAT_ID` 改为你的 chat ID。

4. 安装/检查 Docker Engine + Compose 插件，运行以下命令。邮件默认关闭。已启用邮件的旧版部署须先按[邮件推送配置](market/README.md#邮件推送每日一封取代原来-puregamma-ai-的企业邮箱推送)在 `.env` 中选择邮件 Compose 文件，再重建容器。

   ```bash
   sh scripts/deploy.sh
   python3 scripts/test_telegram.py
   sh scripts/check.sh
   ```

5. 检查特定源是否抓取成功：

   ```bash
   curl -fsS http://127.0.0.1:8765/status
   docker compose logs -f collector
   ```

收到 Telegram 测试消息，并确认 RSSHub 和采集器健康检查通过后，再检查真实新闻投递。默认关闭邮件时，首次部署只需准备 Telegram 配置。

## 行为与安全说明

- 每个订阅源首次返回非空条目时只建立**基线**。之后抓取到的新事件才会推送。
- P0/P1 立即入 Telegram 出站队列。P2 下一整点汇总，每条摘要最多 5 条新闻。P3 只入库。
- 默认 P0/P1 超过 24 小时、P2 超过 6 小时后不再投递，待发记录标为 `expired`。优先按发布时间计算，无发布时间则用最近一次发现时间。
- 对 A（官方）、B（新闻）、C（群组）做信任分级。非官方 B 最高 P1，群组讨论最多 P2，整点摘要推送。不执行自动交易。
- article 去重：source + GUID/URL；event 去重：严格标题清洗 + 6 小时内高相似度。**误合并代价高，策略偏保守**。
- 官方 RSS 直接抓取；RSSHub 只在容器网络内监听，无公网 1200 端口。
- SQLite WAL 事件库保存在 `./data`（60 天维护）；发送队列持久化；Telegram 429 延时退避。
- 使用 Docker Secret 文件保存 Bot Token，`./secrets/telegram_bot_token` 设为 0600；日志从不写出完整 Token。
- 服务仅将健康接口映射到宿主机 `127.0.0.1:8765`。开放此端口给公网会造成信息泄露，不应开放。
- `docker compose down` 可以停止服务，不删除数据库；勿执行 `down -v` 清除资源。

## 配置与调优

来源文件为 `config/sources.json`（标准 JSON），可直接增删源、修改 `interval_seconds`、`trust`、`default_priority`、`enabled`。
在 `settings` 中，`max_notification_age_hours` 和 `max_p2_age_hours` 控制待发时限。可选的 `http_total_timeout_seconds` 默认为 `http_timeout_seconds` 的 3 倍，下载时每读完一块数据检查一次。
修改后执行 `docker compose restart collector`。

100–300 个 RSS 源是待实测的扩展目标，**并不保证在每个网站限流和 RSSHub 路由下可用**。实例 `rsshub` 768MB，`collector` 384MB，总配置 CPU 上限 1.75 vCPU；容器日志轮转。

## 本地测试（无需任何密钥或联网）

```bash
python3 -m unittest discover -s tests -v
SOURCES_PATH=config/sources.json python3 src/main.py --check-config
```

## 存在的明确限制

- 本包没有尝试连接 SSH 主机，也不会自动安装 Docker 到未知系统。
- 基于 RSS/公开 Telegram 页面，延迟不可保证为秒级；RSSHub 缓存 60 秒。RSSHub 失败/站点反爬将体现在 `sources.last_error`。
- Telegram 超时重试可能发生极少量重复发送（至少一次投递，不保证精确一次）。
- Chat 讨论群没有 Telegram 用户会话授权时，公开 RSS 抓取不代表完整接入。
- 按标题精确/高阈值去重，跨语言报道不一定归并，不使用任何 AI 含糊判定。

## InstaBox 持续运行

InstaBox 默认长时间空闲（约 30 分钟）会自动暂停机器；Docker 内的定时抓取也将停止。使用本地已登录的 InstaBox CLI 执行：

```bash
instabox auto-suspend instabox-pg-test 0
```

如果 CLI 返回权限或计划不支持，应在 InstaBox 控制台确认该实例有持续运行权限；未关闭自动暂停前，不应宣称 24/7 实时推送成功。

---

## V3 更新：WatcherGuruChat 有授权的群聊采集器

旧 RSSHub `/telegram/channel/WatcherGuruChat` 因无公开消息预览返回 503。现已禁用该无效路由，改为 MTProto 只读侧车 `group-reader`，**没有 Telegram 用户会话授权时，群采集不算修复完成**。已有 `@AggrNewswire`、`@WatcherGuru` 和 Fed/SEC RSS 不受影响。

当前源码已经包含 `group/Dockerfile` 和 Compose 的 `mtproto` profile。新安装完成上方 VM 部署后即可授权。已有旧版部署请先用 SQLite 在线备份保护 `data/events.db`，并保留现用的 `.env`、`secrets/`、`data/`、Docker 卷、来源配置和本地 Compose 定制。在单独目录解压或检出新源码，比对 Compose、来源配置和项目代码后，再将选定更新应用到原部署目录。VM 内的授权脚本处理 Telegram 登录，旧版文件和数据库的迁移由部署者完成。

授权讨论群读取：**你必须先在 Telegram 用自己的帐号加入 `@WatcherGuruChat`**。再在 <https://my.telegram.org> 获得 Telegram `API_ID` 和 `API_HASH`。这两个值不是 Telegram Bot Token，不要发给聊天，也不要上传到 GitHub。

在 VM 的交互式终端进入原部署目录，运行授权脚本。按提示输入 API_ID/API_HASH、手机号、Telegram 验证码和可能的两步验证密码，授权资料保存在服务器上。

```sh
sh scripts/enable_group.sh
```

用户会话保存为 `data/group/watcherguru.session`。**这相当于授权凭据**：目录需保持私有，不加入版本管理，不对外开放端口，也不要发送给其他人。

该侧车每 20 秒检查新群消息，限定财经关键词、24–2000 字符，最多保留 250 条，发给原 Collector 的内部 RSS。未验证的讨论只归类为 C 信任等级、最多 P2 整点摘要，不作为官方事实。首次连接只建立最新消息的基线，不发送群历史消息。

### InstaBox 真正的持续运行（必须有支持的账户权限）

在已通过 `instabox login` 的 Mac 本地终端执行：

```sh
instabox auto-suspend instabox-pg-test 0
```

如果显示 `manual lifecycle` 未开放/权限不足，则**无法依靠 Docker restart 保证 24/7 运行**。需要 InstaBox 账号获得 manual lifecycle 许可，或搬到支持持续运行的 VPS。不要用循环 SSH、ping 等方式规避暂停限制。

### 验收首条真实新闻

在 VM 的部署目录运行以下只读检查。默认数据库为 `data/events.db`，自定义路径可通过 `DB_PATH` 指定。

```sh
python3 scripts/check_real_news.py
```

只将 SQLite 中 `outbox.status=sent` 且带 Telegram `message_id` 的**真实 RSS 事件**判为成功。安装时的 Bot 测试消息不会纳入此项。首次抓取只做基线，P2 事件等下一个 UTC 整点汇总；若还没有新消息，结果应明确为未验证，而非伪称成功。
