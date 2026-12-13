# tg-dl

> 基于 [tangyoha/telegram_media_downloader](https://github.com/tangyoha/telegram_media_downloader) 的修复分支。
> 支持 Telegram bot 指令、Web UI、OpenList 原生上传、rclone 上传和受保护内容下载。

当前版本：**v2.19.0**（版本号规则：MAJOR 表示破坏性改动或核心重写，MINOR 表示新增功能，PATCH 表示修复/打磨）

[![Docker](https://github.com/QCEnjoyLL/tg-dl/actions/workflows/docker-publish.yml/badge.svg)](https://github.com/QCEnjoyLL/tg-dl/actions/workflows/docker-publish.yml)
[![Release](https://img.shields.io/github/v/release/QCEnjoyLL/tg-dl?label=release&color=blue)](https://github.com/QCEnjoyLL/tg-dl/releases/latest)
[![Tests](https://github.com/QCEnjoyLL/tg-dl/actions/workflows/unittest.yml/badge.svg)](https://github.com/QCEnjoyLL/tg-dl/actions/workflows/unittest.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 为什么有这个分支

上游项目最后一次实质更新停在 v2.2.6（2026-03），但几个影响日常使用的问题一直没有修：

| 现象 | 根因 |
| --- | --- |
| Web 页面任务列表越堆越长，大量 0% 任务，失败任务不能重试也不能删除 | 进度表是一个只增不减的内存字典，失败记录永远停在最后百分比，页面也没有任何操作接口 |
| Telegram bot 的进度消息更新一阵子后彻底不动 | 进度卡片把所有任务拼进一条消息，超过 4096 字符后 `edit_message_text` 报错被静默吞掉，且失败前就已经把「已发送内容」写进缓存，之后不再重试 |
| 上传到网盘后本地文件不删除，硬盘被塞满 | 内置上传用 `rclone copy --ignore-existing`，远端已有同名文件时 rclone 直接跳过、不打印用于判定成功的那行输出，于是永远判定失败，永远不删本地 |
| 停止容器后失败任务丢失 | 仅在 `KeyboardInterrupt` 分支写 `data.yaml`，Docker 默认的 `SIGTERM` 会直接杀掉进程 |

这个分支把这四个问题都修了，并且把镜像构建改成了可用的 GitHub Actions 多架构流水线。

---

## 快速开始

### 方式一：Docker（推荐）

```bash
docker pull ghcr.io/qcenjoyll/tg-dl:latest

mkdir -p ~/tg-dl/{downloads,log,sessions,temp}
cd ~/tg-dl
# config.yaml / data.yaml 已被 .gitignore 忽略（避免把 api_hash 等提交进仓库），
# 这里直接下载模板；data.yaml 需要先创建成文件，否则 bind mount 会建成目录。
curl -fsSL https://raw.githubusercontent.com/QCEnjoyLL/tg-dl/master/config.yaml.example -o config.yaml
touch data.yaml

# 编辑 config.yaml 填入 api_id / api_hash / chat
vi config.yaml

# 首次登录：前台运行，输入手机号和验证码，然后 Ctrl+C
docker run --rm -it \
  -v $PWD/config.yaml:/app/config.yaml \
  -v $PWD/data.yaml:/app/data.yaml \
  -v $PWD/sessions:/app/sessions \
  ghcr.io/qcenjoyll/tg-dl:latest

# 之后后台运行
docker run -d --name tg-dl --restart unless-stopped \
  -p 5000:5000 \
  -e TZ=Asia/Shanghai \
  -v $PWD/config.yaml:/app/config.yaml \
  -v $PWD/data.yaml:/app/data.yaml \
  -v $PWD/downloads:/app/downloads \
  -v $PWD/log:/app/log \
  -v $PWD/sessions:/app/sessions \
  -v $PWD/temp:/app/temp \
  -v $HOME/.config/rclone:/root/.config/rclone \
  --stop-signal SIGINT \
  ghcr.io/qcenjoyll/tg-dl:latest
```

> 若要通过 `http://<host>:5000` 远程打开 Web UI，请在 `config.yaml` 里设置 `web_login_secret`；未设置时进程只会监听容器内的 `127.0.0.1`，端口映射不会生效。建议再套一层 HTTPS 反向代理。

### 方式二：docker compose

```bash
git clone https://github.com/QCEnjoyLL/tg-dl.git
cd tg-dl
cp config.yaml.example config.yaml   # 模板不含任何真实密钥，仓库不跟踪 config.yaml
touch data.yaml
vi config.yaml        # 填 api_id / api_hash / chat
docker compose run --rm tg-dl     # 首次登录
docker compose up -d
```

`docker-compose.yaml` 已包含 `stop_signal: SIGINT` 和 rclone 配置挂载。

### 方式三：源码运行

```bash
git clone https://github.com/QCEnjoyLL/tg-dl.git
cd tg-dl
cp config.yaml.example config.yaml   # 首次运行会自动创建，但模板里是占位符
vi config.yaml                      # 填 api_id / api_hash / chat
pip3 install -r requirements.txt
python3 media_downloader.py
```

Web UI 默认监听 `http://<host>:5000`。**未设置 `web_login_secret` 时只会监听 `127.0.0.1`**，避免把无鉴权的下载队列暴露到局域网；需要远程访问请先设置密码（并建议放在 HTTPS 反向代理之后）。

---

## 配置说明

完整模板见仓库根目录 [`config.yaml.example`](config.yaml.example)（`config.yaml` 本身被 git 忽略，首次运行会自动从模板创建）。

### 必填

| 配置 | 说明 |
| --- | --- |
| `api_id` / `api_hash` | 在 [my.telegram.org/apps](https://my.telegram.org/apps) 申请 |
| `chat` | 要下载的频道/群组，`chat_id` 填写频道的数字 ID 或 `@username` |
| `save_path` | 本地保存目录，容器内默认 `/app/downloads` |
| `media_types` | `video` / `photo` / `document` / `audio` / `voice` / `video_note` |

### 并发（最容易踩坑的两项）

```yaml
# 同时下载的文件数。设太大会频繁 FloodWait，建议 2-3
max_download_task: 2

# Pyrogram 层的并发传输槽位，默认是 max_download_task * 5
# 想让整体更慢更稳，显式调小
max_concurrent_transmissions: 4

# 单个文件的并行分片数（默认 1 = 顺序下载）
# 队列里只有一两个大文件、速度上不去时优先调它，4-8 一般够用
# max_concurrent_chunks: 4
```

Telegram 的 `upload.GetFile` 每次最多返回 1 MiB，Pyrogram 是**一个文件一条顺序流**：
单文件速度 ≈ `1 MiB / 往返延迟`，与带宽基本无关。所以提速只有两条路——
多开文件（`max_download_task`），或者把一个文件切成多段并发拉（`max_concurrent_chunks`，
见 [常见问题](#常见问题) 里的「下载速度慢」）。

> 并行分片同样支持断点续传：失败或被取消时会保留 `temp/` 下的 `.temp` 文件和旁边的 `.temp.json`
> 进度记录，下次重试（或重启后）从已完成的区间继续，不会把几 GB 的文件从头再拉一遍。

> `max_concurrent_transmissions` 现在对**两个客户端**都生效：自动下载用的主客户端，以及 bot 转发
> 媒体 / 直链下载用的 bot 客户端（此前 bot 客户端固定是 Pyrogram 默认的 1，所以那类下载总是一条
> 一条来）。实际传输槽位 = `max(该项, max_download_task × max_concurrent_chunks)`。

### 上传到网盘

在 Web 设置的「上传到网盘」中选择上传方式。已有 rclone 配置继续生效。要查看 OpenList 向 115 网盘传输的进度，可选择「OpenList 原生 API」。

#### OpenList 原生上传

1. 填写 **tg-dl 所在环境能访问的 OpenList 地址**。同一 Docker 网络可使用服务名，例如 `http://openlist:5244`。使用反向代理时保留站点子路径，去掉 `/dav` 和 `/api`。跨主机访问建议用 HTTPS。
2. 填写有目标目录写入权限、可查询自己上传任务的 OpenList Token。设置页回显时会隐藏令牌。修改服务地址时需要重新填写令牌。
3. 核对 OpenList 网页中显示的完整挂载路径。切换时表单会尝试把 `115-upload:/115网盘/临时目录/TG下载` 改为 `/115网盘/临时目录/TG下载`。如果 WebDAV 的根目录指向子目录，请补齐前缀。
4. 保存后可在「已完成」中选一个「仅本地」文件点击「上传」。首次验证可关闭「上传成功后删除本地」，核对网盘里的文件后再按需开启。

```yaml
upload_concurrency: 5
upload_drive:
  enable_upload_file: true
  upload_adapter: openlist
  openlist_url: "http://openlist:5244"
  openlist_token: "替换为 OpenList 令牌"
  remote_dir: "/115网盘/临时目录/TG下载"
  before_upload_file_zip: false
  after_upload_file_delete: false
```

原生方式直接调用 OpenList，不依赖 rclone 或 WebDAV。源码运行请先按 `requirements.txt` 更新依赖。OpenList 需要支持异步上传 `PUT /api/fs/put` 和单任务查询 `POST /api/task/upload/info`，并预留接收文件所需的临时空间。使用反向代理时请检查请求体大小和超时限制。

- **分阶段进度**。先计算 SHA-1 并发送至 OpenList，随后每 2 秒查询一次网盘任务。各阶段独立计数，切换阶段时百分比可能回落。网盘速度和剩余时间根据进度变化估算，分片完成前可能暂时没有读数，秒传可能直接完成。
- **文件保护**。任务成功且 ID 和大小匹配后才按设置删除本地文件。已有同名文件时不覆盖，只有大小和 SHA-1 均匹配才计为「云端已有」。网盘无法提供哈希时保留本地文件。rclone 的哈希开关不影响此规则。
- **中断恢复**。任务 ID 写入 `sessions/history.db`（或 `TDL_HISTORY_DB`）。重启 tg-dl 后自动查询已接收的任务。连续查询失败或状态和进度 30 分钟无变化时，保留文件和任务 ID，点「上传」可恢复查询。如果还没拿到 ID、任务已取消或失败，请核对云端后手动补传。清空完成记录也会清除相关任务 ID。
- **并发**。OpenList 自动上传、手动补传与恢复查询共用 `upload_concurrency`。OpenList 自身的工作线程数也会影响实际并发。

#### rclone 上传

```yaml
upload_drive:
  enable_upload_file: true
  upload_adapter: rclone
  remote_dir: "115:Telegram"      # rclone remote 名
  rclone_path: /app/rclone/rclone # Docker 镜像内已内置
  after_upload_file_delete: true  # 写 false 就保留本地文件（修复：此前显式 false 会被忽略）
  before_upload_file_zip: false   # 开启后按「完整原文件名.zip」上传
  hash_check: true                # 云端同名同大小时再比一次 MD5（默认开）
```

开启上传前压缩时，每个任务在下载目录下使用独立的临时目录。云端文件名保留原扩展名，例如 `clip.mp4` 和 `clip.zip` 分别上传为 `clip.mp4.zip` 和 `clip.zip.zip`。旧版上传的 `clip.zip` 不会自动重命名，首次重传可能多占一份空间。

> 上传成功后删除本地是**已修复**的逻辑；如果 rclone 返回非 0，文件会被保留并在日志中记录退出码，方便重试。
> 成功分两种：`upload new file ... success` 表示真正传了新文件，`remote already has ..., upload skipped` 表示云端已有相同文件、跳过了传输（同样算成功，且不会改动云端文件日期）。
>
> `hash_check` 默认开启：远端同名同大小时会先比较 MD5，内容不同就重新上传，避免「只比大小」把不同的文件当成已上传后删掉本地。
> 后端不支持哈希（部分网盘没有 MD5）时会告警并退回只比大小；确定不需要可设 `hash_check: false`。

自动上传和手动补传都按当前文件的实际大小显示进度。rclone 读完文件后，上传页显示 99% 和「等待确认」，成功退出后才更新完成记录。重传流量不会计入文件大小。

每次补传只执行一轮 rclone 复制，底层重试参数设为 2，非空文件的传输上限为文件大小的两倍。连续 5 分钟没有新的单文件进度时会中止本次上传，保留本地文件。正常推进的慢速上传没有总时长限制。若反复失败，请在 `log/tdl.log` 中查看对应文件的 rclone 报错。

### 下载与上传解耦、磁盘空间保护

上传在后台进行，不占用下载 worker：下载完一个文件就交给后台上传器，worker 立即去取下一个
队列项，所以 `max_download_task` 的并发不会被慢网盘拖成一条一条。

默认上传不设并发上限（有多少传多少）。如果网盘限制连接数、或者机器/带宽扛不住同时传太多，
可以加一个上限，超出的文件排队等待（在 Web UI「上传到网盘」分组里也能改，保存即生效）：

```yaml
# 后台上传并发：0 = 不限（默认）；N = 最多同时上传 N 个文件，其余排队
upload_concurrency: 0
```

启用「上传成功后删除本地」时，上传成功后自动删除本地文件。上传失败会保留本地文件，历史记录保持「仅本地」，
可以点「上传」重试。代价是**下载可能跑在上传前面**，所以有一个磁盘闸门：

```yaml
# 下载盘（save_path 与 temp/ 所在磁盘）剩余低于该值时暂停下载
# 等后台上传删掉本地文件、空间恢复后自动继续；0 = 关闭保护
min_free_space_gb: 2
```

- 暂停时会打印 warning（`磁盘空间不足：剩余 … 低于预留 …，暂停下载…`），恢复时打印 info
- 恢复阈值是「预留值 + 20%」的滞回，避免刚好卡在边界上来回暂停/继续
- 如果单个文件本身就大于整块磁盘，会直接失败并在「失败」里写明原因，而不是无限等待
- 进度可在 `GET /get_download_status` 的 `disk` 字段查看：`free / reserve / paused`
- Hot reload 生效（Web UI 改配置无需重启）

### 目录与文件名

`file_path_prefix` 决定保存目录层级，可选 `chat_title` / `media_datetime` / `media_type` / `chat_id`：

```yaml
file_path_prefix:
- chat_title
- chat_id        # 建议加：两个频道同名时不会写进同一个目录
- media_datetime
```

> 目录默认按频道标题命名，而 Telegram 允许两个频道使用相同标题 —— 此时相同消息 ID 的文件会互相覆盖。
> 加上 `chat_id` 层级即可彻底避免；没加时程序检测到同名频道会打印一次告警。

### bot

```yaml
bot_token: "your_bot_token"
allowed_user_ids:
  - "me"
```

bot 进度卡片已限制长度，不会再因为任务多而停止更新；发 `/help` 能看到完整命令列表，以及每条命令带中文说明的示例（可直接复制）。
有新版本时，帮助卡片底部会多出一行「🆕 发现新版本：vX.Y.Z（当前版本 vA.B.C）」加 Release 地址。

### Web

```yaml
web_host: 0.0.0.0
web_port: 5000
web_login_secret: "改成你的密码"
# 仅在本机调试时打开：Werkzeug 交互式调试器可执行任意代码，
# 因此只在监听 127.0.0.1 时生效，绑定到 0.0.0.0 会被忽略并告警。
# debug_web: true
```

> **安全提示**：登录密码现在由浏览器直接提交到后端比较（旧的 AES 加密 key 硬编码在前端，只是混淆），所以务必通过 HTTPS 反向代理访问。`web_login_secret` 也支持 werkzeug 的 `pbkdf2:` 哈希。会话签名密钥默认每个进程随机生成；需要重启后保持登录可设置 `TDL_WEB_SECRET_KEY` 环境变量。

---

## Web UI

界面完全重写过，不再依赖 layui，静态资源从 ~880KB 降到 ~120KB（CSS/JS 合计，不含 logo 等文档图片）。
页面品牌名为 **TeleVault**（仓库名仍是 tg-dl），Logo 为「归档环 + 下载箭头」，登录页与 favicon 一致。

**登录页**

![登录页](docs/ui-login.png)

**浅色**

![浅色主题](docs/ui-light.png)

**深色**

![深色主题](docs/ui-dark.png)

**在线编辑配置**

![编辑配置](docs/ui-config.png)

**失败任务与失败原因**

![失败列表](docs/ui-failed.png)

**移动端**

![移动端](docs/ui-mobile.png)

> 截图由 `preview/screenshots.ps1` 从本地静态预览生成（`preview/build.py` 的 mock 数据，
> 不需要 Telegram 会话）：`powershell -ExecutionPolicy Bypass -File preview\screenshots.ps1`。

功能：

- **明暗主题**：默认跟随系统，右上角可手动切换，选择记在 `localStorage`，刷新不丢
- **顶部概览**：下载中、上传中、已完成、失败数量，以及运行/暂停状态（数量来自服务端计数，与分页无关）
- **四个标签**：下载中、上传中、已完成、失败；支持深链，`http://host:5000/#failed` 直接打开失败页
- **上传中**：显示文件名、大小、上传进度、上传速度与剩余时间；顶部速度条同时显示 `↓ 下载 / ↑ 上传` 速度
- **仅本地重新上传**：「已完成」里只保留本地文件的行（上传失败或未启用上传）带「上传」按钮，点一下只重传这一个文件
- **搜索与筛选**：顶部搜索框按文件名 / 频道 / ID / 路径 / 失败原因过滤；「已完成」页签可按
  `全部 / 仅本地 / 已上传 / 云端已有` 筛选。搜索和筛选都在**服务端**执行（SQLite），历史再长也只返回当前页
- **分页**：每页默认 25 条，可选 25 / 50 / 100 / 200；切换标签各自记住页码，每页条数记在 `localStorage`
- **历史持久化**：完成 / 失败记录存在 `sessions/history.db`（SQLite，可用环境变量
  `TDL_HISTORY_DB` 指定路径），**没有条数上限**，容器重启、重新部署后历史仍在
- **新版本提示**：左上角版本号后出现 `↑ vX.Y.Z` 就说明有新版本，点一下打开 Release 页；
  服务端每 15 分钟查一次 GitHub Release 并缓存，离线 / 限流 / 访问不了 GitHub 时不显示提示，
  不影响使用；**点版本号本身可立即检查更新**（会弹出结果或失败原因），不想联网检查可设
  环境变量 `TDL_VERSION_CHECK=0`
- **一键清空**：「已完成」页签有「清空已完成」（只删记录，不删本地文件，两步确认），「失败」页签有「全部重试 / 清空失败」
- **全局暂停提示**：点右上角「暂停」后顶部出现暂停横幅，下载中每一行标注 `已暂停` / `单条暂停`，速度冻结显示 `—`
- **单任务控制**：每个下载中的任务可以「暂停 / 继续 / 删除」，暂停只影响该条消息，不影响其他任务
- **失败可操作**：每行「重试」直接重新入队（无需重启）、「删除」清除记录（并同步从 `ids_to_retry` 移除，重启后不会再排队）
- **已完成**：显示完成时间与保存路径，可一键复制路径或删除记录；标签区分 `已上传`（新文件）、`云端已有`（远端已有、跳过上传）和 `仅本地`
- **登录 / 退出登录**：配置了 `web_login_secret` 时右上角出现退出按钮
- **在线改配置**：齿轮按钮打开配置面板，默认是带中文解释的表单（已填写的自动回填、未填写的留空），
  可按分组修改常见参数；顶部可切到「YAML 原文」编辑特殊配置。保存前校验，空值即删除该项，
  `api_hash` / `bot_token` / `web_login_secret` / 代理密码以掩码显示，不修改就不会覆盖；需要重启的项会在保存后列出
- **移动端适配**：窄屏自动隐藏次要列，表格自适应
- **可访问性**：键盘可完成全部操作（Tab 导航、方向键切换标签页、Esc 关闭配置面板、危险操作二次确认），焦点环、对比度和 `prefers-reduced-motion` 均已处理

接口（需要登录态）：

| 接口 | 方法 | 说明 |
| --- | --- | --- |
| `/get_download_list?already_down=false` | GET | 下载中的任务 JSON（含 `paused` 状态）；可加 `page/page_size/q` 分页搜索 |
| `/get_download_list?already_down=true` | GET | 已完成任务；加 `page/page_size/q/upload_state` 时服务端分页过滤，返回 `{rows,total,all_total,page,pages}` |
| `/get_failed_list` | GET | 失败任务；同样支持 `page/page_size/q` 服务端分页 |
| `/get_uploading_list` | GET | 上传阶段 `stage`、进度 `upload_progress`、速度 `upload_speed` 和剩余时间 `eta`，支持 `page/page_size/q` |
| `/get_download_status` | GET | 速度（`download_speed` / `upload_speed`）、运行状态，以及 `downloading/uploading/completed/failed` 四个总数、`upload_enabled` |
| `/get_latest_version` | GET | 最新 Release 与本机版本对比（`current/latest/newer/url`，读缓存，不阻塞） |
| `/pause_task?chat_id=&message_id=` | POST | 暂停单条任务 |
| `/resume_task?chat_id=&message_id=` | POST | 恢复单条任务 |
| `/delete_task?chat_id=&message_id=` | POST | 删除任务（下载中会中止该文件） |
| `/retry_failed?chat_id=&message_id=` | POST | 重试单条，省略 `message_id` 重试该 chat；两者都省略则重试全部失败记录 |
| `/retry_upload?chat_id=&message_id=` | POST | 重新上传一条「仅本地」的完成记录（不重新下载） |
| `/retry_upload_all?q=` | POST | 将所有页面中匹配搜索词的「仅本地」记录加入上传队列，省略搜索词时处理全部本地记录 |
| `/clear_failed?chat_id=&message_id=` | POST | 删除失败记录（省略 `message_id` 清空该 chat，两者都省略清空全部） |
| `/clear_completed?chat_id=` | POST | 清空已完成记录（不删除本地文件） |
| `/get_config` | GET | 读取 `config.yaml` 原文（密钥掩码） |
| `/set_config` | POST | 校验并保存 YAML 原文，返回已生效 / 需重启的配置项 |
| `/get_config_form` | GET | 配置表单的字段定义、当前值和 YAML 原文 |
| `/set_config_form` | POST | 保存配置表单，返回字段级错误或已生效 / 需重启的配置项 |
| `/logout` | POST | 退出登录 |

> 重试是把消息重新放回下载队列，需要进程仍在运行。配置了 `bot_token` 时进程常驻，可以随时重试；纯一次性下载模式请直接重启程序，会从 `data.yaml` 的 `ids_to_retry` 重新排队。

### 配置热更新说明

`upload_drive.upload_adapter`、`openlist_url`、`openlist_token` 和 `remote_dir` 保存后对新开始的上传生效。正在上传的文件继续使用原来的地址和凭据。切换方式不会接管已交给 rclone 的任务。

保存配置后，以下项**立即生效**：`media_types`、`file_formats`、`file_path_prefix`、`file_name_prefix`、`file_name_prefix_split`、`hide_file_name`、`enable_download_txt`、`after_upload_telegram_delete`、`drop_no_audio_video`、`log_level`、`date_format`、`max_concurrent_chunks`、`min_free_space_gb`、`upload_concurrency`、`forward_limit`、`language`、广告过滤相关项、`upload_drive.*`、`web_login_secret`。

以下项需要**重启进程**：`api_id`、`api_hash`、`bot_token`、`chat`、`proxy`、`save_path`、`web_host`、`web_port`、`max_download_task`、`max_concurrent_transmissions`、`allowed_user_ids`、`start_timeout`。

### 本地预览界面

没有 Telegram 会话也能调 UI：

```bash
python preview/build.py
python -m http.server 8123 --directory .
# 打开 http://127.0.0.1:8123/preview/index.html?theme=dark
```

预览页用 mock 数据填充，`preview/` 和 `docs/` 都不会进镜像。

---

## 停止服务

**请务必优雅停止**，否则当前批次的失败任务不会写回 `data.yaml`：

```bash
docker stop tg-dl            # 镜像已设置 STOPSIGNAL SIGINT
# 或
systemctl stop tg-dl         # 服务里配置 KillSignal=SIGINT
```

宿主机直接跑源码时用 `Ctrl+C`，不要 `kill -9`。

---

## 构建与发布镜像

仓库自带 [`.github/workflows/docker-publish.yml`](.github/workflows/docker-publish.yml)：

- 推送到 `master` / `main`、推送 `v*` tag、或在 Actions 页面手动触发时构建
- 推送前先运行 `compileall` 语法检查和完整 `Tests` 测试套件，通过后才构建并推送到 **GHCR**：`ghcr.io/qcenjoyll/tg-dl`
- 版本号只有一处来源：`utils/__init__.py` 的 `__version__`。镜像标签、git tag、GitHub Release 全部由它校验并生成，不会互相对不上
- 推送默认分支时更新 `latest`、分支名和 `sha-xxxxxxx`。推送版本标签（如 `v2.19.0`）时发布 `2.19.0` 和 `2.19` 镜像。
- 镜像内注入 `org.opencontainers.image.version` / `.revision`，并在 tag 构建推送后通过 `docker inspect` 校验标签一致
- 版本镜像推送成功后自动创建同名 **GitHub Release**，正文包含 `CHANGELOG.md` 对应章节和镜像拉取命令。如果该版本已发布，工作流会报错并保留原 Release。
- Pull Request 只构建不推送，也不会创建 Release

### 发布新版本

1. 更新 `utils/__init__.py` 里的 `__version__`（如 `2.19.1`）。
2. 在 `CHANGELOG.md` 顶部添加 `## v2.19.1` 章节，同步更新 README 顶部版本号和折叠区内的版本记录。
3. 提交后打标签，将分支和标签一起推送到远端。
   ```bash
   git tag v2.19.1
   git push origin master v2.19.1
   ```

> `v*` tag 必须与 `utils/__init__.py` 中的 `__version__` 完全一致，且同名 Release 不能已存在，否则工作流会直接失败——避免发布说明、镜像标签与实际运行代码对不上。

### 多架构

默认只构建 `linux/amd64`，因为 arm64 下 PyTgCrypto 需要在 QEMU 中编译，耗时很长。需要时在 Actions 里手动触发并填写：

```
linux/amd64,linux/arm64
```

Release 正文里的架构列表取自这次构建的实际参数。

### 拉取私有镜像

GHCR 包默认是私有的，二选一：

1. 在 GitHub → Packages → `tg-dl` → Package settings 里改为 Public
2. 先登录再拉取：

```bash
echo <你的PAT> | docker login ghcr.io -u QCEnjoyLL --password-stdin
```

PAT 需要 `read:packages` 权限。

---

## 常见问题

**Q：大文件下到一半总是失败，日志还写「文件引用过期」？**
v2.9.1 已修。底层 Pyrogram fork 会吞掉 `upload.GetFile` 的异常，把只下载了一部分的临时文件当成完成品返回；
旧版的大小校验又把它当成引用过期。现在下载器会在流提前结束时按 1 MiB 块边界自动续传，
只有连续 3 次完全没有进展才判定失败，并在失败记录里写明「只收到 X / 应为 Y 字节」。

**Q：下载到一半失败了 / 容器重启了，之前的进度会丢吗？**
v2.11.0 起不会。失败或中断时 `.temp` 会保留，重试（Web UI 的「重试」、`data.yaml` 的
`ids_to_retry`、或进程重启后的自动重排）从最后一个完整的 1 MiB 边界继续，末尾不完整的分片
会先截掉，不会重复写字节。启动时只清理 7 天前的 `.temp`（没人再重试的残留），想彻底重下
就手动删掉 `temp/` 目录下对应的 `.temp`。

**Q：日志一直刷 `[-500 TIMEOUT] ... caused by "upload.GetFile"`，这个文件一直下不下来？**
这是 **Telegram 存储节点取文件超时**，不是文件过期，也不是程序 bug；重试同一条会一直得到同样的结果。v2.9.3 起失败页会直接显示这条原因并给出提示，不再笼统地说「下载中途中断」。

常见原因和排查顺序：

1. **MTU 不匹配（云服务器 + Docker 最常见）**：登录、收发消息正常，但每个文件下载都在固定位置超时，通常是 Docker 网络 MTU 1500 与云厂商链路不一致，大包被丢弃。
   ```bash
   # 在宿主机上测试（能通则 MTU 正常，超时/丢包则说明链路有问题）
   ping -M do -s 1472 -c 3 149.154.167.51
   # 不行就依次试小一点的包，直到能通，例如 -s 1400
   ```
   给 Compose 网络加 MTU 后重启容器：
   ```yaml
   networks:
     default:
       driver_opts:
         com.docker.network.driver.mtu: "1400"
   ```
2. **并发过高被 Telegram 限速**：把 `max_download_task` 降到 1-2，`max_concurrent_transmissions` 降到 1-2，重启后再试。
3. **出口 IP 被限**：换个出口 IP，或在 `config.yaml` 配置代理（用户客户端和 bot 都会走）：
   ```yaml
   proxy:
     scheme: socks5
     hostname: 127.0.0.1
     port: 1080
   ```
4. **只有个别文件失败**：可能是该文件所在的存储 DC 暂时异常，隔一段时间重试，或换代理线路。

**Q：下载速度慢，怎么提速？**
先分清瓶颈在哪：

1. **单个文件慢**：这是默认行为。Pyrogram 对同一个文件只保持一条顺序流（一次 1 MiB 的
   `upload.GetFile`），所以单文件速度上限约等于 `1 MiB ÷ 往返延迟`——100 ms 延迟就是 ~10 MB/s，
   200 ms 就只有 ~5 MB/s，和你的带宽没关系。
   把 `max_concurrent_chunks` 调成 4-8 即可让它把文件切成多段并发拉（默认 1 = 关闭）：
   ```yaml
   max_concurrent_chunks: 4
   ```
   段与段之间共用同一条媒体会话，不会多建连接；仍保留「流提前结束自动续传」的语义。
   太高（>8）容易触发 FloodWait，收益也会变小。
2. **队列整体慢**：`max_download_task` 是同时下载的文件数，默认 2。带宽富余时提到 4-6；
   程序会自动把 `max_concurrent_transmissions` 抬到 `max_download_task × max_concurrent_chunks`，
   保证并行段不会互相排队。
3. **网络本身**：`ping api.telegram.org` 看延迟，走代理/机场线路时延迟和抖动往往才是瓶颈；
   换线路比调参数更有效。
4. 两项都调完仍然慢，按上面 `[-500 TIMEOUT]` 那节的顺序排查（MTU、出口 IP、存储 DC）。

**Q：速度只有几十 KB/s，日志里全是 `[420 FLOOD_PREMIUM_WAIT_X]`，还有几个任务直接失败？**
这是 **Telegram 对账号的限流**，不是线路问题，换服务器没有用。`FLOOD_PREMIUM_WAIT` 的官方含义是
「等 X 秒再试，或者订阅 Premium 解除这个限制」——免费账号的 `upload.GetFile` 请求打到一定量后
就会被这样压速（每个 1 MiB 的块都要等十几秒，折算下来正好六七十 KB/s），并发越高越容易触发。

v2.10.2 起：

- 遇到限流会**按 Telegram 给出的秒数等待并续传**，不会再把文件直接判失败
- 单文件下载中途被限流也在流内等，已下载的字节不会丢

能显著改善的做法：

1. **降低并发**：`max_download_task: 1~2`，`max_concurrent_chunks: 1`。被限速时多开只会让
   请求更快撞上限流
2. **换账号 / 用 Premium 账号**：Premium 会直接解除这个限制，这也是最有效的办法
3. **暂停一段时间**：限流是按时间窗口算的，停几小时再跑通常能恢复一阵
4. 失败页的「失败原因」会写明这是账号级限流，可直接点「重试」

**Q：`/download ... N 0` 发出去了，bot 一直只有那条回执，没有进度卡片？**
v2.10.1 已修。原因有两层：一是扫描历史阶段 `node.is_running` 还没置位，卡片不会刷新；二是
v2.9.4 的空页兜底用 `Client.get_chat_history` 续扫，而它不支持 `reverse`，会把「最新消息」
当成续页返回，导致反向扫描到末尾后又从头重扫，任务永远结束不了。升级后扫描阶段就会出卡片，
扫描结束自动转成常规状态。

**Q：下载任务一直 0%，是不是卡住了？**
看 `log/tdl.log`。Web 的「下载中」标签只反映开始过下载的消息，队列里的大量消息不会同时推进；把 `max_download_task` 控制在 2-3 更稳。如果某条任务显示 100% 但一直不动，通常是该文件还在等待上传或收尾，可点「删除」清掉。

**Q：bot 说下载成功，网页还显示 100% 下载中？**
v2.6.6 已修：任务结束时会把记录从「下载中」移到「已完成」。旧版本请升级，或手动删除该行。

**Q：暂停单条任务会怎样？**
只影响这一条消息的传输进度，其他任务继续；「删除」会中止该文件并把它从列表中移除，重启后也不会再重新下载（如需重下请用失败页的重试或手动调整 `last_read_message_id`）。

**Q：升级后 bot 只回「Direct download…」，日志没有报错，下载也不开始？**
v2.7.0 / v2.7.1 的配置表单曾把 `file_formats` 写成文本 `"['all']"`、空频道写成 `null`，导致所有媒体格式被判定为「跳过」、频道初始化异常。升级到 **v2.7.3** 会自动修复 `file_formats` 并跳过空频道（日志会说明原因）；如果提示 `chat_id` 缺失，到 Web UI「下载的频道 / 群组」重新填写一次即可。

**Q：日志里的「Generating LALR tables」是什么？**
过滤器语法分析器（ply）的启动日志，正常现象，不是错误。

**Q：改配置会不会重启？**
大部分下载/上传行为项立即生效；`api_id`、`bot_token`、`chat`、`save_path`、端口等需要重启，保存后 Web UI 会列出需要重启的项。

**Q：后台一直显示「连接异常：Cannot set properties of null」，按钮也点不动？**
浏览器缓存了旧版 `app.js` 而后端已经升级。v2.7.1 起静态资源带版本号不会再发生；如果仍遇到，按一次 `Ctrl+F5`（Mac：`Cmd+Shift+R`）强制刷新即可，页面顶部也会出现同样的提示和「重新加载」按钮。

**Q：左上角有个「跳到主要内容」是什么？**
这是无障碍的跳过导航链接，只有用键盘 Tab 聚焦时才会出现，平时不会显示；回车会把焦点移到主内容区。

**Q：云端明明已经有这个文件，为什么还重新上传 / 显示「新文件」？**
v2.8.1 起上传前会先 `rclone lsjson --stat` 检查目标：同名且大小一致就跳过，标记为「云端已有」，云端文件日期不会被改动。现在（v2.15.3 起）还会用 `hash_check` 再比一次 MD5：同名同大小但内容不同的远端文件会被重新上传，不再被误判成「已存在」后删掉本地。如果仍显示新上传，请对照日志里的完整远端路径 —— 很可能是传到了另一个目录（例如 `save_path` 改动后路径前缀不同）。服务端按哈希去重、保留旧对象的情况也会被告警并改判为「云端已有」。

**Q：上传成功但本地没删？**
检查日志里是否有 `rclone upload failed, exit code ...`。修复后的逻辑只在返回码为 0 时删除；非 0 会保留文件并打印 rclone 输出尾部，按报错处理即可（常见是 WebDAV 423、磁盘配额、token 过期）。

**Q：「仅本地」是什么意思？怎么补传？**
「仅本地」表示文件已下载，tg-dl 尚未确认网盘上传成功。可能是未启用上传、上传失败或任务查询中断。
启用上传后，Web UI「已完成」页签里这类记录会出现「上传」按钮，点一下只重传这一个文件（不会重新下载）；
本地文件已被删除时会提示「本地文件不存在」。上传进度和速度可以在「上传中」页签查看。

批量补传时，选择「已完成 → 仅本地」，点击「一键上传」。有搜索词时只处理匹配的记录，范围包括所有分页。已在上传或排队的任务、不可用文件和本批次重复路径会跳过。提示中的数量表示已加入队列的文件数，实际结果以「已完成」中的状态为准。批量补传沿用 `upload_concurrency` 和上传成功后删除本地文件的设置。

**Q：重启后会不会重复下载？**
不会。`last_read_message_id` 和 `ids_to_retry` 存在 `data.yaml`，已完成的跳过，失败的重新排队。

**Q：下载历史存在哪？有上限吗？怎么清空？**
v2.13.0 起存在 `sessions/history.db`（SQLite，可用环境变量 `TDL_HISTORY_DB` 换成别的路径），
**没有条数上限**，重启后仍在。`docker-compose.yaml` 已经挂载 `./sessions`，所以容器重建也不会丢；
数据库文件不可写时会自动退回内存模式（只丢重启前的历史）并打印告警。
清空：Web UI「已完成」页签的「清空已完成」（只删记录，不删本地文件）、「失败」页签的
「清空失败」；也可以直接停掉容器后删除 `sessions/history.db`。

**Q：支持 115 / OpenList / WebDAV 吗？**
支持。通过 OpenList 挂载 115 时，可使用 [OpenList 原生上传](#openlist-原生上传) 查看网盘阶段的进度。通过 rclone 连接 WebDAV 时，只能看到文件发送到 WebDAV 服务的进度。

---

## 与上游的差异

- 修复上述五个问题（见文末[修复清单](#修复清单)）
- bot 帮助卡片：按钮改指本仓库与 BotFather，底部附每条命令带说明的可复制示例
- 修复 Web 写接口契约（真实 JSON）、认证绕过、rclone 命令注入、上传失败误删本地、任务卡死等 P0 问题
- 重写 Web UI 与登录页：明暗主题、概览卡片、单任务暂停/恢复/删除、在线配置编辑、退出登录、失败重试/删除、移动端适配、深链；移除 layui 与前端假 AES 加密，静态资源从 ~880KB 降到 ~120KB（CSS/JS 合计）
- 统一下载补丁链（`fast_download` + 断点续传 + 流截断守卫），失败/中断留下的 `.temp` 在重试时从断点继续；依赖升到 Flask 3.1 / Werkzeug 3.1
- 下载历史改为 SQLite 持久化（`sessions/history.db`，无条数上限），列表由服务端分页 / 搜索 / 筛选，
  Web UI 支持一键清空已完成与失败记录
- bot 帮助卡片与 Web UI 都带新版本提示（后台每 15 分钟查一次 GitHub Release，可 `TDL_VERSION_CHECK=0` 关闭）
- Web UI 四页签（下载中 / 上传中 / 已完成 / 失败）：上传进度与上传速度可视，「仅本地」记录可一键重新上传
- 重写 Dockerfile：加 `tzdata`、`PYTHONUNBUFFERED`、OCI 标签、`STOPSIGNAL SIGINT`
- 重写镜像工作流：GHCR + buildx 缓存 + 语法检查，移除上游依赖 Docker Hub secrets 的旧流水线
- 测试 job 改为必过（`Tests`），修复上游遗留的测试腐化，并覆盖 Web 接口、rclone 参数、上传失败删除和任务终态
- 移除上游的 Windows PyInstaller 发布流水线（依赖已废弃的 `actions/create-release@v1`）
- 清理上游遗留配置：`dependabot.yml`（会自动开一堆依赖 PR）、`stale.yml`、`issue_label_bot.yaml`、issue 模板、`codecov.yml`、赞赏二维码图片

功能、配置项和 Telegram 侧行为与上游保持一致，可以直接替换使用；已有的 `config.yaml` / `data.yaml` / session 文件可以继续复用。

---

## 更新日志

> **从 v2.9.3 及更早版本升级（源码运行）**：`config.yaml` / `data.yaml` 在旧版本里是被 git 跟踪的，
> 直接 `git pull` 会因本地改动被拒绝，或被删掉。先备份再升级：
>
> ```bash
> cp config.yaml ~/config.yaml.bak && cp data.yaml ~/data.yaml.bak
> git checkout -- config.yaml data.yaml   # 让 git 能接受上游删除这两个文件
> git pull
> mv ~/config.yaml.bak config.yaml && mv ~/data.yaml.bak data.yaml
> ```
>
> Docker / compose 用户不受影响（配置本来就是挂载进容器的，从未进过镜像）。

[最新发布](https://github.com/QCEnjoyLL/tg-dl/releases/latest) · [完整更新日志](CHANGELOG.md)

<details>
<summary><b>查看各版本更新记录</b></summary>

<details>
<summary><b>v2.19.0</b> — 一键补传「仅本地」文件</summary>

- 在「已完成 → 仅本地」中一键上传全部匹配文件，支持跨页搜索和批量补传。
- 跳过已经排队、正在上传或不可用的文件，沿用上传并发限制和成功后删除设置。

</details>

<details>
<summary><b>v2.18.0</b> — OpenList 原生上传、网盘进度与重启恢复</summary>

- 新增 [OpenList 原生上传](#openlist-原生上传)，可在 Web 设置中切换，原有 rclone 配置继续生效。
- 分阶段显示进度，估算网盘速度和剩余时间。重启后可继续跟踪已接收的任务。
- 自动上传和手动补传共用并发上限，结果不明时保留本地文件。

</details>

<details>
<summary><b>v2.17.1</b> — 修复上传大小异常、重试卡住和压缩覆盖原文件</summary>

- 按单文件实际大小显示上传进度，等待网盘确认时显示 99%。限制重试流量，无进展超时后保留本地文件。
- 上传前压缩使用独立临时目录，云端保留完整文件名，例如 `clip.mp4.zip`。
- 修复手动重试下载后任务计数失准的问题。

</details>

<details>
<summary><b>v2.17.0</b> — 新增 upload_concurrency 后台上传并发上限</summary>

- 新增 `upload_concurrency`：0 = 不限并发（默认，保持原行为）；N = 最多同时上传 N 个文件，其余按提交顺序排队
- Web UI「上传到网盘」分组可直接修改，保存即热更新；排队中的文件提前显示「上传中」并禁用重新上传
- 手动「重新上传」是单文件操作，不受上限影响

</details>

<details>
<summary><b>v2.16.3</b> — 复制真实路径、清理原子写残留、移动端截图与全仓格式化</summary>

- `hide_file_name: true` 时列表继续掩码，但「复制」按钮复制真实路径（新增 `copy_path` 字段）
- 启动清理顺带删除崩溃残留的 `.tgdl-tmp-*.tmp`（超过 1 小时）
- `preview/screenshots.ps1` 改为调用 `preview/screenshots.py`（DevTools 协议），移动端截图不再被
  Chrome 最小窗口宽度裁切，6 张 README 截图全部重拍
- 全仓 `ruff format` 一次性格式化，与 pre-commit 的 ruff-format 对齐

</details>

<details>
<summary><b>v2.16.2</b> — 未启用开关配色修复、/add_filter 提示与 Bot 回归测试</summary>

- 配置面板未启用开关在深色下几乎隐形（滑块与弹窗同色），改为独立明暗色阶并补齐悬停反馈
- `/add_filter` 缺少参数时回复用法说明，重复添加不再写入重复项
- 补充 Bot 命令回归测试（直链下载、区间校验、`stop_task` 目标会话、过滤器持久化）

</details>

<details>
<summary><b>v2.16.1</b> — 续传/上传解耦/磁盘闸门/Bot/热更新集中修复与仓库整理</summary>

- 修复并行分片切回单流续传的稀疏文件损坏风险，`.temp.json` 改为原子写入并纳入启动残留清理
- 修复解耦上传与「重新上传」并发互斥、`rclone` 子进程取消终止、Bot 进度卡片过早结束及 `hide_file_name: true` 重传失败
- 磁盘闸门增加并发空间预占与取消唤醒，Web UI 新增磁盘暂停横幅、修复服务端筛选空态与轮询竞态
- 修复 Bot 多个遗留命令缺陷；配置热更新精确 diff，支持 `log_level` / `forward_limit` 实时生效与 `min_free_space_gb` 小数输入；版本检测支持代理；清理无用依赖与遗留文件

</details>

<details>
<summary><b>v2.16.0</b> — 下载与上传解耦、磁盘空间保护</summary>

- **下载与上传解耦**：下载完成后立即交给后台上传器（`UploadDispatcher`），download worker 立即处理下一条消息；历史先记为「仅本地」，上传成功后自动更新为「已上传 / 云端已有」
- **磁盘空间保护**（`min_free_space_gb`，默认 2 GB）：下载盘剩余空间低于预留值时自动暂停下载，待上传删除本地文件、空间恢复到预留值 +20% 后自动继续
- `/get_download_status` 增加 `disk` 字段；退出时按模式排空或取消未完成上传，保留本地文件以便下次重试

</details>

<details>
<summary><b>v2.15.3</b> — 上传哈希校验、并行分片断点续传、防同名目录冲突</summary>

- 修复 `after_upload_file_delete: false` 等显式布尔项被忽略的问题，以及无 `file_size` 媒体被当成残缺文件删除的问题
- 新增 `upload_drive.hash_check`（默认开启）：远端同名同大小时先比对 MD5，不一致则重传；并行分片下载支持保留 `.temp.json` 断点续传
- Web UI 删除取消的任务不再误重试；bot 客户端同步扩大传输并发池；支持 `file_path_prefix: chat_id` 避免同名频道互相覆盖
- 发布流水线增加测试门禁、Pyrogram 依赖固定为 commit + sha256、`setup.py` 补全安装元数据

</details>

<details>
<summary><b>v2.15.2</b> — 版本检测更快、可手动检查</summary>

- 检测缓存从 6 小时缩短到 15 分钟，Web UI 每 10 分钟刷新提示，新版本发布后很快就能看到
- 检查失败会写 warning 日志并通过 `/get_latest_version` 返回 `error`，方便定位网络问题
- 点击左上角版本号可**立即检查更新**（已是最新 / 发现新版本 / 失败原因）

</details>

<details>
<summary><b>v2.15.1</b> — 修复「已完成」操作列按钮显示不全</summary>

- 「上传 / 复制 / 删除」三个按钮超出操作列宽度，最后一颗被表格裁掉；桌面 216px、≤1060px 200px、
  ≤900px（图标模式）118px，三档都留有余量

</details>

<details>
<summary><b>v2.15.0</b> — 「上传中」页签、上传速度与「仅本地」重新上传</summary>

- 任务列表细分 下载中 / 上传中 / 已完成 / 失败：上传中显示进度、上传速度与剩余时间，
  顶栏速度同时显示 `↓ 下载 · ↑ 上传`
- 「已完成」里「仅本地」的行新增「上传」按钮，只重传这一个文件，不重新下载；成功后变为
  「已上传 / 云端已有」
- 新增 `GET /get_uploading_list`；`/get_download_status` 增加 `uploading` / `upload_speed` / `upload_enabled`

</details>

<details>
<summary><b>v2.14.0</b> — 新版本提示（bot 帮助卡片 + Web UI）</summary>

- 后台每 6 小时查一次 GitHub Release 并缓存：bot `/help` 卡片底部提示新版本与 Release 地址，
  Web UI 左上角出现 `↑ vX.Y.Z` 胶囊，点击直达 Release 页
- 新增 `GET /get_latest_version`；断网 / 限流 / 访问不了 GitHub 时静默跳过，
  可用 `TDL_VERSION_CHECK=0` 关闭检测

</details>

<details>
<summary><b>v2.13.2</b> — 修复长列表里鼠标滚轮滚不动</summary>

- 列表容器只保留 `overscroll-behavior-x: contain`：之前 `overflow-x: auto` 让另一轴也变成滚动容器，
  加上 `overscroll-behavior: contain` 后指针停在表格上时滚轮被吞掉，必须移到列表外才能滚页面

</details>

<details>
<summary><b>v2.13.1</b> — 修复「失败」页签轮询 404</summary>

- 「失败」列表的分页参数拼成了 `/get_failed_list&page=…`（缺少 `?`），切到失败页签或删除任务后
  刷新列表会报「连接异常：HTTP 404」；改为根据地址里是否已有 `?` 选择分隔符

</details>

<details>
<summary><b>v2.13.0</b> — 下载历史持久化（SQLite），服务端分页与一键清空</summary>

- 完成 / 失败记录从内存（原来各 500 条上限）改为 `sessions/history.db`（SQLite，`TDL_HISTORY_DB` 可改路径），
  **不再有条数上限**，重启、重建容器后历史仍在；数据库不可写时自动退回内存模式
- 列表接口支持 `page / page_size / q / upload_state`，由 SQLite 直接过滤和分页；
  Web UI 的搜索、上传状态筛选、翻页全部走服务端，历史很长也只传当前页
- 「已完成」页签新增「清空已完成」（只删记录、不删本地文件），「失败」页签保留「全部重试 / 清空失败」；
  「全部重试」现在一次重试全部历史失败记录，不再只覆盖当前页
- 徽章与概览数字改由 `/get_download_status` 的服务端计数驱动；单次 `GetMessages` 按 Telegram 上限 200 条分批

</details>

<details>
<summary><b>v2.12.0</b> — Magpie 风格重绘 Web UI，新增搜索筛选与批量失败操作</summary>

- 参照 `yetone/magpie` 重绘 Web UI：单色线性图标、顶栏分段视图切换器、圆角分组卡片与行内弹出式药丸按钮，浅色/深色对比度全部符合 WCAG AA
- 新增实时搜索、已完成上传状态筛选、失败列表「全部重试 / 清空失败」、自动刷新开关与密码显隐
- 修复移动端隐藏进度条、单条暂停按钮状态不同步、长错误信息不可展开等问题，同步更新预览截图

</details>

<details>
<summary><b>v2.11.4</b> — bot 帮助示例改为逐条换行详解，点明群组与范围</summary>

- 命令示例改成命令一行 + 下一行 `#` 说明（点明来源/目标群组与消息范围），随 bot 语言翻译

</details>

<details>
<summary><b>v2.11.3</b> — 帮助卡片示例加说明，README 修复清单折叠到文末</summary>

- bot 命令示例每条加上说明（`/get_info ...  # 获取群组和用户信息`），说明随语言翻译
- README：「修复清单」折叠后移到文末；同步顶部版本号与镜像标签示例

</details>

<details>
<summary><b>v2.11.2</b> — bot 帮助卡片加「命令示例」区块</summary>

- 卡片底部新增代码块，`/help`、`/get_info`、`/download`、`/forward`、`/listen_forward`、
  `/forward_to_comments`、`/set_language`、`/stop` 每条命令一行示例，手机上可长按复制

</details>

<details>
<summary><b>v2.11.1</b> — bot 按钮改指向本项目，移动端补上速度显示</summary>

- bot 帮助卡片的 `Github` 按钮改指向本仓库，`Join us` 换成 `BotFather`（https://t.me/BotFather）
- 移动端：文件名下方显示每条任务的 `↓ 12.48MB/s`，列表头显示总速度 `↓ 4.28 MB/s`；
  之前窄屏会把速度列和顶部速度胶囊都隐藏，手机上完全看不到速度

</details>

<details>
<summary><b>v2.11.0</b> — 断点续传，下载补丁链收敛，依赖升级</summary>

- **断点续传**：失败/中断都会保留 `.temp`，重试从最后一个完整的 1 MiB 边界继续，不再从 0
  重下；启动时清理 7 天前的残留
- **下载补丁链收敛为一条**：`get_file` 只包一层，`handle_download` = 截断守卫 → 并行分片 →
  断点续传 → fork 原实现，单文件并行分片与顺序下载共用同一套失败/清理语义
- **跨文件系统的最终移动放到线程池**：复制 2 GB 文件时不再卡住进度卡片和 Web UI
- **Web 线程与下载线程的竞态**：`download_status` 的清理改到下载循环线程执行
- **长跑内存上限**：媒体组 caption 缓存按会话限 64 组，失败列表每会话限 500 条
- 依赖升级到 Flask 3.1 / Werkzeug 3.1 / Flask-Login 0.6.3，CI 增加 `ruff` 门禁

</details>

<details>
<summary><b>v2.10.3</b> — 清理死代码与依赖，修正速度单位</summary>

- 删除 `utils/crypto.py` 与 `utils/file_management.py`（都已没有调用方），并从
  `requirements.txt` 去掉只被它们用到的 `pycryptodome`，镜像构建少编译一个 C 扩展
- `format_byte` 不再把「小于 1 字节」按位显示，空闲时的顶部速度由 `0.0b/s` 变成 `0B/s`
- README 的「更新日志」移到文末，首屏只留简介、徽章和快速开始

</details>

<details>
<summary><b>v2.10.2</b> — 处理 Telegram 免费账号限流、修正顶部速度</summary>

- **`FLOOD_PREMIUM_WAIT` 不再直接判失败**：Telegram 对免费账号会回
  `[420 FLOOD_PREMIUM_WAIT_X]`（等 X 秒，或订阅 Premium 解除），以前只有 `FloodWait` 被处理，
  这个错误会直接让文件标记失败。现在按秒数等待后继续，单文件下载途中也会边等边续传
- **顶部速度 = 列表各行速度之和**：以前顶部读的是另一套全局计数器（3 秒无回调就归零），
  被限速时顶部一直是 `0 B/s`、列表却显示几十 KB/s
- 失败原因里会写明这是账号级限流，并给出「降低并发 / 稍后重试 / 改用 Premium」的建议

</details>

<details>
<summary><b>v2.10.1</b> — 修 `/download N 0` 扫不完、bot 没有进度卡片</summary>

- **`/download ... N 0`（下到最新）永远跑不完**：v2.9.4 的空页兜底改调了 `Client.get_chat_history`
  续扫，但它不支持 `reverse`，返回的是「最新消息」而不是「offset 之后的消息」；反向扫描到达历史
  末尾后会被拽回最新处，从此在同一段里来回重扫，`node.is_running` 永远不置位
- **空页 = 没有更多消息**：现在只重试一次（防瞬时失败），仍为空就结束，不再换 API
- **扫描阶段也显示进度卡片**：新增 `TaskNode.is_scanning`，扫描历史时卡片照常刷新
  （任务数 / 已完成 / 正在下载的文件进度），扫描结束再转常规状态；异常中断也会退出扫描态

</details>

<details>
<summary><b>v2.10.0</b> — 单文件并行分片下载（默认关闭）</summary>

- **单文件提速**：以前一个文件只有一条顺序流，速度被 `1 MiB ÷ 往返延迟` 锁死，
  `max_download_task` 只在队列里堆了多个文件时才有用。新增 `max_concurrent_chunks`：
  把一个文件切成 N 段并发拉取，共用同一条媒体会话（不多开会话、不多建连接）
- **默认 1，行为完全不变**；网络延迟高（>100 ms）时设 4-8，单个大文件也能跑满带宽。
  段与段之间仍保留「流提前结束自动续传」语义，只有连续 3 次无进展才判失败
- 并行段各占一个传输槽位，启动时自动把 `max_concurrent_transmissions` 抬到
  `max_download_task × max_concurrent_chunks`，避免并行段互相排队
- Web UI「并发与超时」新增「单文件并行分片」，改完即时生效（新任务生效，进行中的任务不变）
- README 补「下载速度慢」排查：先分清是单文件慢、队列慢还是线路慢

</details>

<details>
<summary><b>v2.9.6</b> — 操作列不再裁掉「确认删除」</summary>

- **「确认删除」按钮被裁掉**：操作列固定 150px，而「暂停 / 继续 + 确认删除」需要 156px，
  表格是 `table-layout: fixed` + `overflow: hidden`，超出部分直接被切掉；实测连未进入确认态的
  「删除」也已被裁掉 10px。桌面端操作列加宽到 196px
- **窄屏（≤900px）两个操作按钮一起溢出**：操作列只有 104px 却要塞两个带文字的按钮（需要 148px）。
  现在窄屏（含平板竖屏）按钮改为纯图标，与移动端原有一致；每个按钮补上 `title`，悬停可看完整说明
- 操作按钮的可访问名称统一走 `setActionLabel()`，`aria-label` 与 `title` 不再各写一份

</details>

<details>
<summary><b>v2.9.5</b> — 构建镜像时自动发 Release</summary>

> Release 自动化上线后的第一个版本。v2.9.4 没有单独发布过，它的全部修复都包含在本版本里。

- **构建镜像时自动创建对应版本的 GitHub Release**：版本号只有 `utils/__init__.py` 一处来源，
  镜像标签、git tag、Release 不会再各说各话
- 镜像推送成功后才发 Release（失败不留半成品）；已存在的 Release 自动跳过，可安全重跑
- 手动推 `v*` tag 会校验与 `__version__` 是否一致；`CHANGELOG.md` 缺对应章节时在构建前就失败
- 镜像注入 `org.opencontainers.image.version`，`docker inspect` 可查版本；README 增加 Release 徽章
- 本版本同时包含 v2.9.4 的全部修复，见下一节

</details>

<details>
<summary><b>v2.9.4</b> — 已下载判定、配置原子写入、Web 鉴权加固</summary>

- **已存在的文件按字节数校验**：旧条件 `file_size or file_size == media_size` 会把任何非空残留文件当成已完成，半截文件永远不再重下
- **`file_formats` 支持按扩展名填**：`mp3` / `mov` / `docx` 不再因为 mime 子类型（`mpeg` / `quicktime` / 长串 `vnd.openxmlformats-...`）而整类文件被静默跳过
- **`config.yaml` / `data.yaml` 不再进 git**：仓库只跟踪 `config.yaml.example`，首次运行自动创建；`api_hash` 等密钥不会被误提交到公开仓库
- **配置写入改为原子写**：进程退出、磁盘写满、bind mount 场景下不再把 `config.yaml` 截断成空文件
- **安全加固**：`debug_web` 仅在 `127.0.0.1` 生效；`/login` 连续失败 5 次锁定 60 秒；运行期清空 `web_login_secret` 不再立刻解除鉴权
- **bot**：修复配置写到名为 `d` 的文件、非法过滤表达式仍继续建任务、`/remove_replace_ad` 逻辑反了等问题
- 其它：`media_types` 写成字符串不再导致所有消息被跳过；`get_chat_history_v2` 空页兜底不再下错范围；失败重试提示更准确；GB 级文件去重不再整文件读进内存

</details>

<details>
<summary><b>v2.9.3</b> — 失败原因可诊断（-500 TIMEOUT）</summary>

- 修复 **`[-500 TIMEOUT] ... caused by "upload.GetFile"` 反复失败、看不出原因**：
  Pyrogram fork 吞掉的真实异常现在会被捕获并写进失败原因，不再只报「下载中途中断，未生成文件」
- Telegram 侧 5xx 不再无意义地重开同一 offset，直接带原因失败；网络类错误按指数退避重试
- Web UI「失败」页新增**失败原因**列，并给出可执行的排查提示（MTU / 出口 IP / proxy / 并发）

</details>

<details>
<summary><b>v2.9.2</b> — 文档隐私清理</summary>

- **隐私清理**：README、`config.yaml` 模板、配置表单提示与预览页里的示例频道 ID、示例文件名
  统一换成通用占位数据，文档截图同步重拍，不再出现真实使用场景中的频道 / 文件信息

</details>

<details>
<summary><b>v2.9.1</b> — 大文件截断自动续传</summary>

- 修复**大文件下载中途截断却被误报为「文件引用过期」**：Pyrogram fork 会吞掉 `GetFile` 异常，
  只收到 5MB 的残缺文件会被当成下载完成，随后又被当成引用过期反复重试
- 新增 `pyrogram_guard`：数据流少于 `file_size` 时按 1MiB 边界自动续传，连续 3 次无进展才判定失败
- 下载失败原因会写入失败记录（传输中断 / 引用过期 / 其他异常），日志更准确

</details>

<details>
<summary><b>v2.9.0</b> — 任务列表分页、暂停/删除/重试修复</summary>

- **任务列表分页**：默认 25 条/页，可选 25 / 50 / 100 / 全部，每页条数会被记住
- 修复**全局暂停后列表没有暂停反馈**：新增暂停横幅、行内「已暂停 / 单条暂停」标签，速度显示 `—`
- 修复**删除任务无效**：Web 传的字符串 `chat_id` 与 int 键不匹配导致删除/重试/单条暂停全部静默失效，现在统一规范化
- 修复**失败任务无法重试**：同一类型问题；频道不在配置中时改用临时任务节点重试，并给出具体失败原因

</details>

<details>
<summary><b>v2.8.2</b> — 远端目录跨平台计算</summary>

- 远端目录计算与平台无关（先统一分隔符再 `dirname`/`relpath`），修复 Linux 下 Windows 风格路径目录丢失
- `remote_dir` 为 `115:` 这类裸远端时不再生成 `115://`

</details>

<details>
<summary><b>v2.8.1</b> — 云端已有文件判定</summary>

- 修复「云端已有文件却显示新文件上传成功、云端日期还是几天前」：上传前用 `rclone lsjson --stat`
  检查同名同大小文件并直接跳过（标记 **云端已有**）；上传后再核对远端，若服务端去重保留旧对象也改判为云端已有
- 修复 `save_path` 带斜杠/反斜杠时远端目录残留本地绝对路径、导致重复上传到新目录的问题
- 上传日志现在同时打印本地路径与完整远端路径，便于核对

</details>

<details>
<summary><b>v2.8.0</b> — Web UI 更名 TeleVault、上传结果可区分</summary>

- **Web UI 更名为 TeleVault**，换用新的归档 + 下载箭头 Logo（登录页、favicon 同步）
- **上传结果可区分**：「已完成」标签现在区分 `已上传`（真正传了新文件）、`云端已有`（rclone 判定远端已有相同文件、跳过上传）和 `仅本地`；
  bot 卡片与日志也会分别统计这两种成功
- 修复 `aligo` 上传适配器在上传时必然抛 `TypeError` 的问题

</details>

<details>
<summary><b>v2.7.4</b> — 完整 chat id、列表细节</summary>

- 任务列表显示完整 chat id（不再被截断）
- 「已完成」标签增加数量徽标
- 表格顶部对齐，ID/文件名/时间不再错位；「已上传 / 仅本地」状态移到文件名前

</details>

<details>
<summary><b>v2.7.3</b> — 保存配置后下载被静默跳过</summary>

- 修复「保存配置后所有下载都被跳过、日志里没有任何报错」：
  `file_formats` 被早期表单写成字符串 `"['all']"`、空 `chat_id` 被写成 `null`，导致整批任务静默失败。
  现在加载时会自动修复 `file_formats`、跳过空频道并给出明确日志。
- 若日志提示「config.yaml 中有一个 chat 缺少 chat_id」，到 Web UI「下载的频道 / 群组」重新填写一次即可。

</details>

<details>
<summary><b>v2.7.2</b> — YAML 原文编辑、file_formats 兼容</summary>

- 修复配置面板「YAML 原文」显示不全：文本框铺满对话框、自动换行、只有自身滚动
- `file_formats` 兼容列表与文本两种写法（`all` / `mp3, flac` / 粘贴的 `['all']` 都会正确写成列表）
- 只有旧版 `chat_id` 的配置会正确回填到频道列表

</details>

<details>
<summary><b>v2.7.1</b> — 静态缓存导致页面空白</summary>

- **修复旧静态缓存导致后台空白**：升级镜像后如果浏览器还在用上一版 `app.js`，会出现「连接异常：Cannot set properties of null」并且配置 / 退出按钮点不动。现在静态资源带 `?v=<版本号>`、HTML 禁止缓存，页面与后端版本不一致时会直接提示强制刷新。
- 界面初始化失败时顶部会显示错误原因和「重新加载」按钮，而不是静默失效。

> 升级后若仍显示旧界面，按一次 `Ctrl+F5`（Mac：`Cmd+Shift+R`）即可。

</details>

<details>
<summary><b>v2.7.0</b> — 配置表单</summary>

- **配置表单**：Web UI 的配置编辑从纯 YAML 文本框改成带中文说明的表单，已填写的项自动回填、未填写的留空；
  另保留「YAML 原文」标签页用于表单没覆盖的高级配置
- 字段级校验与逐项报错，保存时原子写入并保留未在表单中暴露的字段

</details>

<details>
<summary><b>v2.6.6</b> — Web UI 重做、版本号规范化</summary>

- **Web UI 重做**：全新视觉与交互，支持登录/退出登录、配置在线编辑、单任务暂停/恢复/删除
- **任务状态真实化**：下载完成后从「下载中」移入「已完成」，不再出现 bot 已成功而网页仍显示 100% 的僵尸任务；已完成列表有上限，不会无限吃内存
- **配置在线编辑**：Web UI 可直接编辑 `config.yaml`，密钥默认掩码显示；保存后立即生效的项会提示，需要重启的项会单独列出
- **CI 变严格**：测试 job 改为必过（不再是 `continue-on-error`），并修掉了上游遗留的测试腐化
- **版本号规范化**：去掉 `-fork.1` 后缀，改为语义化版本

</details>

</details>

---

## 修复清单

<details>
<summary><b>1. rclone 上传后正确删除本地文件</b></summary>

`module/cloud_drive.py`

```diff
- rclone copy "<file>" "<remote_dir>/" --create-empty-src-dirs --ignore-existing --progress
- if "Transferred" in s and "100%" in s and "1 / 1" in s: os.remove(local)
+ rclone copyto "<file>" "<remote_dir>/<name>" --no-traverse --progress
+ if retcode == 0: os.remove(local)
```

- 改用 `copyto`，目标文件名明确，不再依赖目录语义
- 去掉 `--ignore-existing`，同名不同大小的文件会被正确覆盖，而不是被当成"已存在"
- 去掉 `--size-only`：同名同大小但内容不同的远端文件不会被误判为已上传后删掉本地
- 成功判定改为 **rclone 返回码**，不再解析进度文本；小文件秒传也能正确删除本地
- 子进程参数改为 argv 列表（不经过 shell），避免频道标题/文件名里的 `$()`、反引号造成命令注入
- 失败时打印 rclone 退出码和输出尾部，便于排查

</details>

<details>
<summary><b>2. bot 进度卡片不再假死</b></summary>

`module/pyrogram_extension.py` + `module/app.py`

- 下载、上传、云盘上传三个区块各自最多显示 5 条，其余折叠为 `… +N`
- 整体长度硬限制在 4000 字符以内
- **只有 Telegram 确认接收后才更新本地缓存**；编辑失败下一轮会重试，不会永久停更
- 单独处理 `MessageNotModified`，避免无意义告警
- 进度卡片刷新间隔由 1 秒放宽到 3 秒，显著减少 FloodWait

</details>

<details>
<summary><b>3. 失败任务可见、可重试、可删除</b></summary>

`module/download_stat.py` / `module/web.py` / `media_downloader.py` / `templates/index.html`

- 下载失败时立刻从「下载中」列表移除，不再留下永远 0% 的僵尸行
- 失败记录写入独立登记表，Web UI 新增 **Failed** 标签页，每 3 秒刷新
- 每一行可以 **重试**（重新入队，无需重启）或 **删除**（仅清除记录）
- 新增接口：`/get_failed_list`、`/retry_failed`、`/clear_failed`

</details>

<details>
<summary><b>4. 停止容器不再丢任务状态</b></summary>

- Dockerfile 增加 `STOPSIGNAL SIGINT`，`docker stop` 走 `KeyboardInterrupt` 分支，正常写回 `data.yaml`
- `docker-compose.yaml` 增加 `stop_signal: SIGINT` 和 `stop_grace_period: 2m`
- 失败任务同时保留在 `data.yaml` 的 `ids_to_retry` 中，下次启动仍会自动重排

</details>

<details>
<summary><b>5. 断点续传，失败不白下</b></summary>

`module/pyrogram_guard.py` / `module/fast_download.py` / `media_downloader.py`

- fork 的 `handle_download` 失败时会删掉 `.temp`，重试从 0 开始；现在保留半成品，重试（Web UI
  的「重试」、`data.yaml` 的 `ids_to_retry`、或进程重启后的自动重排）从最后一个**完整的 1 MiB
  边界**继续，末尾不完整的分片先截掉，保证不会重复写字节
- 启动时清理 7 天前的 `.temp`（没人再重试的残留），其余保留
- 下载补丁链收敛为一条：`get_file` 只包一层，`handle_download` = 截断守卫 → 并行分片 → 断点续传
  → fork 原实现，单文件并行分片与顺序下载共用同一套失败/清理语义
- 跨文件系统的最终移动（`shutil.move` 会复制整个文件）放到线程池，2 GB 文件不再卡住进度卡片

</details>

---

## 致谢

- 原始项目：[Dineshkarthik/telegram_media_downloader](https://github.com/Dineshkarthik/telegram_media_downloader)
- 中文增强与 bot/Web UI：[tangyoha/telegram_media_downloader](https://github.com/tangyoha/telegram_media_downloader)
- Telegram 客户端：[Pyrogram](https://github.com/pyrogram/pyrogram)（本分支使用 tangyoha 的 patch 版）

## License

MIT，与上游一致。请只下载你有权保存的内容，并遵守 Telegram 服务条款与当地法律。
