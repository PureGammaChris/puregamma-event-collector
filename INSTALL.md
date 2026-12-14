# 安装和升级事件采集器

`puregamma-event-collector-0.1.0-rc.3.tar.gz` 和同名 ZIP 包含相同版本的应用、Compose 配置、安装脚本和离线测试。目标平台为 Linux VM，需要 Docker Engine、Docker Compose v2、Python 3 和 curl。首次启动时 Docker 需要拉取镜像，LibreTranslate 需要下载模型，RSS 源和 Telegram Bot API 也需要网络。镜像、模型、用户凭据和运行数据均由部署环境提供。

## 校验并解包

将所选安装包和同次发布的 `SHA256SUMS` 放入新的空目录。先核对校验结果中所选文件显示 `OK`，再解包。以下命令在 Linux VM 上执行。

```sh
sha256sum --check --ignore-missing SHA256SUMS
tar -xzf puregamma-event-collector-0.1.0-rc.3.tar.gz
cd puregamma-event-collector-0.1.0-rc.3
```

若下载 ZIP，将解压命令换为 `unzip puregamma-event-collector-0.1.0-rc.3.zip`。

在解压目录运行以下命令可离线复查安装包。测试使用模拟行情和投递服务，部分测试在本机回环地址启动临时 HTTP 服务。建议使用 Python 3.13 和 Docker Compose v2。

```sh
python3 -m unittest discover -s tests -v
```

## 首次安装

在新解压目录中创建本机配置，编辑 `.env` 里的 `TELEGRAM_CHAT_ID`。准备好当前 Bot Token，由部署脚本在 VM 的交互终端中读取。

```sh
install -m 600 .env.example .env
```

保存后，先检查来源和 Compose 配置，再启动服务。

```sh
SOURCES_PATH=config/sources.json python3 src/main.py --check-config
docker compose config -q
sh scripts/deploy.sh
sh scripts/check.sh
```

请确认 `sh scripts/check.sh` 能读取本机采集器的 `/status`，并检查容器状态。已发布的 `0.1.0-rc.1` 安装包中，部署脚本在连续 6 次探测失败后仍可能返回成功。更新后的脚本会打印容器日志并以非零状态退出。若服务仍在启动，稍后重新运行检查即可，无需重复部署。

如需检查实际投递，`python3 scripts/test_telegram.py` 会向配置的聊天发送一条测试消息。等采集到新事件后，`python3 scripts/check_real_news.py` 会从本机数据库读取真实新闻的投递记录。邮件和群组授权分别见 [邮件推送](market/README.md) 和 [群组授权](README.md#v3-更新watcherguruchat-有授权的群聊采集器)。

## 已有部署升级

RC3 沿用 RC2 的 SQLite 表结构。升级后待发新闻到达投递时间时，超过时限的记录会标记为 `expired`。已有的研判评分保留，尚未评分的记录按[目标整点收盘价](market/README.md#研判时效和核对)核对。

1. 另选空目录解包。备份当前部署的 SQLite 数据库和持久卷。正在写入的 SQLite 数据库使用在线备份或停服后制作一致快照。私下保存 `.env`、`secrets/`、`data/` 和现有来源、Compose 定制。
2. 比较并更新原安装目录中的应用和 Compose 文件，保留原项目目录、Compose 项目名和数据挂载。逐项合入 `config/sources.json` 的变更。
3. 如果原先已启用邮件，在原 `.env` 保留 `EMAIL_ENABLED=true`，将 `compose.email.yaml` 追加到现有 `COMPOSE_FILE`。原来使用默认文件组合的 Linux 部署可设置 `COMPOSE_FILE=compose.yaml:compose.override.yaml:compose.email.yaml`。密码和收件人文件沿用原路径。如果由外部服务显式传入 `-f`，也将邮件文件加入其参数。
4. 在原目录运行 `docker compose config -q`，确认生效的服务、挂载及配置，再用原有的 Compose profile 启动更新后的服务并运行 `sh scripts/check.sh`。回滚时恢复升级前的代码和配置，在同一项目中重新创建服务；如需还原数据，使用升级前的一致备份。

## 从 Git 提交构建分发包

构建主机需要 Bash、Git、gzip 和 GNU sha256sum。在源码检出目录运行：

```sh
bash scripts/package.sh ./dist HEAD
```

脚本从指定提交读取 `VERSION` 和分发文件，生成两个压缩包与 `SHA256SUMS`。发布包自身可在无 Git 环境部署。
