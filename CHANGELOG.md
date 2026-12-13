# Changelog

版本号规则：MAJOR（破坏性改动或核心重写）/ MINOR（新增功能）/ PATCH（修复、依赖、文档、UI 打磨）。

## v2.19.0

### 一键上传本地文件

- 在「已完成 → 仅本地」点击「一键上传」，即可补传所有分页中符合当前搜索条件的文件。清空搜索词后可补传全部本地记录。
- 自动跳过正在上传、已排队、文件不可用和本批次路径重复的记录。提交后显示入队和跳过的数量，可在「上传中」查看进度。
- 批量补传沿用现有网盘设置和 `upload_concurrency` 并发上限。开始上传前再次检查文件和记录，避免上传排队期间被替换的文件。
- 批量任务在排队时取消也会清除「上传中」状态，方便再次补传。
- 上传失败会保留本地文件，确认成功后按「上传成功后删除本地」设置处理。

## v2.18.0

### OpenList 原生上传

- 在 Web 设置的「上传到网盘」中选择「OpenList 原生 API」，即可直接上传到 OpenList 挂载的网盘，包括普通 115 网盘。原有 rclone 和 aligo 配置仍可使用。
- 上传页分开显示发送至 OpenList 和上传至网盘的进度。每 2 秒查询一次网盘任务，按进度变化估算速度和剩余时间。分片上传时读数可能间歇更新。
- 自动上传和手动补传共用并发上限。已接收任务的 ID 保存到历史数据库，重启后优先恢复查询，避免重复发送文件。
- 任务失败或无法确认结果时保留本地文件。遇到同名文件时不覆盖，只有大小和 SHA-1 均匹配才标记为「云端已有」。

### 升级与配置

- 升级后仍沿用原上传方式。切换时填写 OpenList 服务地址和 Token，核对以 `/` 开头的挂载路径。无需填写 WebDAV 的 `/dav` 或 rclone 的 remote 名。
- 源码运行请执行 `python -m pip install -r requirements.txt` 安装新增依赖。Docker 镜像已包含依赖。

## v2.17.1

### 上传与重试

- 自动上传和手动补传按实际文件大小显示进度，重试流量不再累加到文件大小。读完文件后显示 99% 和「等待确认」，收到 rclone 成功结果后才更新完成记录。
- 限制 rclone 的重试次数，单次传输上限为非空文件大小的两倍。连续 5 分钟没有新进展时停止上传，保留本地文件，释放上传槽位。
- 修复手动重试下载后任务总数未更新，导致一次性下载提前结束或无法退出的问题。

### 上传前压缩

- 每次压缩使用独立临时目录，防止覆盖源 ZIP 文件或同名压缩包。上传失败或取消时清理临时文件。
- **开启压缩的用户请注意**，云端文件名改为完整原文件名加 `.zip`。例如 `clip.mp4` 上传为 `clip.mp4.zip`，旧版的 `clip.zip` 会保留，首次重传可能多占一份空间。

### 文档

- README 的版本列表默认折叠，展开后仍可按版本查看更新详情。

## v2.17.0

### 新增

- **`upload_concurrency` 上传并发上限**：默认 `0` = 不限（保持「有多少传多少」的原行为）；
  填 `N` 后最多同时上传 `N` 个文件，其余按提交顺序排队，适合网盘限制连接数或机器较弱时
  - Web UI「上传到网盘」分组新增「同时上传文件数」，保存后**热更新**，无需重启
  - 排队中的文件在「已完成」里就显示「上传中」并禁用「重新上传」按钮，避免同一文件重复提交
  - 手动「重新上传」是单文件操作，不受该上限影响

### 变更

- 上传槽位改为在**提交给调度器时**就占用（之前是任务真正开始上传时），这样排队中的任务也能被
  Web UI 正确识别为上传中，不会在等待期间被再次提交

### 测试

- 覆盖上传并发上限的排队顺序、调大上限后新任务立即开跑、非法值按 0 处理、热更新生效
- 覆盖 `download_task` 在上传槽位已被占用时不重复提交

## v2.16.3

### 修复

- **`hide_file_name: true` 时复制路径只有 `****.mp4`**：列表里继续掩码文件名/路径，但「复制」按钮改为
  复制真实路径（接口新增 `copy_path`），方便去磁盘上找文件
- **崩溃残留的原子写临时文件没人清理**：`utils.atomic_write` 通过 `.tgdl-tmp-*.tmp` 落盘，进程被强杀
  会在目标目录留下这些文件；启动清理现在会删除超过 1 小时的残留（`.temp` / `.temp.json` 规则不变）
- **移动端截图被裁切**：`preview/screenshots.ps1` 用的 Chrome `--window-size` 有最小窗口宽度，390px
  实际按 512px 渲染再裁剪；改为 `preview/screenshots.py` 走 DevTools 协议 `Emulation.setDeviceMetricsOverride`
  截真正的 390×760，重新生成全部 6 张 README 截图

### 变更

- 全仓执行 `ruff format`（纯格式化，无逻辑改动），与 `.pre-commit-config.yaml` 里新增的 `ruff-format`
  钩子对齐；`make format` 现在能直接通过

### 测试

- 新增 `hide_file_name` 掩码 + 真实复制路径、原子写临时文件清理的回归测试

## v2.16.2

### 修复

- **配置面板未启用开关在深色下「消失」**：未启用态的滑块用的是 `--card`，与弹窗底色同为 `#232327`，整个开关只剩一圈空心胶囊。现在开关有独立的 `--switch-track` / `--switch-border` / `--switch-thumb` 明暗色阶，深色下滑块 `#d4d4dc`（约 8.4:1），浅色轨道加深到 `#d4d4dc`、边框 `#8e8e98`（满足 3:1 非文本对比度），并补齐开启/关闭两态的悬停反馈与滑块颜色过渡
- **`/add_filter` 无文本时不回应**：命令缺少参数时直接 return，用户收不到任何提示；现在会回复用法说明，且重复添加同一规则不再写入重复项

### 测试

- 补充 Bot 命令回归测试：`download_from_link` 多余参数提前返回、消息缺失时 `await` 回复、`download_from_bot` 区间倒置与无效链接提示、`stop_task` 使用 `chat.id`、`add_filter` 持久化 `bot.yaml` 与去重

## v2.16.1

### 修复

- **并行分片切回单流时的文件损坏风险**：`max_concurrent_chunks > 1` 失败后会留下稀疏 `.temp` 与 `.temp.json`，切回单流顺序续传时不再盲信文件长度，检测到 `.temp.json` 会丢弃稀疏临时文件从头下载；分片状态 sidecar 改为原子写入，且进度上报严格单调递增；启动清理同步回收过期/孤立的 `.temp.json`
- **解耦上传并发与生命周期问题**：为后台上传与 Web UI「重新上传」增加按 `(chat_id, message_id)` 互斥锁并在「已完成」页签显示「上传中」状态；任务取消或退出时主动终止 `rclone` 子进程并清理临时 zip；Bot 进度卡片等待后台上传完成后再结束；修复 `hide_file_name: true` 时「已完成」重新上传路径被掩码覆盖的问题
- **磁盘空间闸门与 Web UI 横幅**：预留阈值钳位至磁盘总容量、并发下载前预占空间避免超额放行、支持任务取消/关闭保护时立即唤醒等待；Web UI 新增顶部磁盘空间不足暂停横幅，并修复服务端筛选无结果时不显示「清空筛选」以及后台轮询静默丢弃搜索/翻页请求的问题
- **Bot 遗留命令与配置热更新**：修复 `download_from_link`、`download_from_bot`、`stop_task`、`add_filter` 的多处缺陷并清理未注册的废弃广告指令，`bot.yaml` 改为按需原子写入；`Application.update_config` 改为按 `chat_id` 匹配；`reload_hot_config` 改为按实际变更 diff 报告 `applied` / `restart`，支持 `log_level`、`forward_limit` 实时热更新及 `min_free_space_gb` 表单小数输入
- **云盘、版本检测、日志与上游边界问题**：`rclone_mkdir` 增加按目录并发锁、`zip_file` 移至后台线程、`aligo_upload_file` 增加目录缺失防护；`version_check` 支持透传代理配置并脱敏错误中的凭据；业务日志统一迁移至 `loguru`；修复 `LogFilter`、`BaseFilter.check_type`、`replace_date_time`、`truncate_caption`（UTF-16 偏移）、`convert_message_entity`、`forward_multi_media`、`proc_cache_forward`、`save_msg_to_file` 等多处边界缺陷

### 变更

- 清理未使用的运行时依赖（`PyYAML`、`requests`）及遗留文件（`utils/updates.py`、旧版截图、`media_downloader.spec`、`gen_filter_cache.py`、`pylintrc`）
- 开发工具链升级至 Python 3.9–3.13 兼容版本，统一使用 `ruff` + `mypy` + `pytest`
- 对齐 `setup.py`、`CONTRIBUTING.md`、`CODE_OF_CONDUCT.md`、`README.md` 与 `preview/build.py` 预览配置字段

## v2.16.0

### 新增

- **下载与上传解耦**：rclone 上传不再占着下载 worker。下载完成后立即把文件交给后台
  上传器（`UploadDispatcher`，**不限制并发**），worker 马上取下一个队列项，所以
  `max_download_task` 的并发不会被一个慢网盘拖成「一条一条」。历史记录先写成
  「仅本地」，上传成功后自动更新为「已上传 / 云端已有」；上传失败则保持「仅本地」，
  本地文件保留，Web UI 的「上传」按钮可重试
- **磁盘空间保护**（`min_free_space_gb`，默认 2 GB）：下载前检查 `save_path` 和
  `temp/` 所在磁盘的剩余空间，低于预留值就暂停下载并告警；后台上传删除本地文件、
  空间恢复到预留值 +20% 后自动继续，避免「下载一直跑、上传跟不上」把磁盘写满。
  设 `0` 关闭；文件本身大于整块磁盘时会直接失败并给出原因，而不是无限等待
- `/get_download_status` 增加 `disk` 字段（剩余空间、预留值、是否因空间不足暂停）

### 变更

- 退出时等待后台上传：一次性运行（无 `bot_token`）会等上传全部完成；常驻模式最多等
  60 秒，超时的上传被取消但本地文件保留，下次启动或 Web UI 可重试
- 新的 `module/disk_guard.py`、`module/upload_dispatch.py` 及对应测试

## v2.15.3

### 修复

- **`after_upload_file_delete: false` 不生效**：布尔项原来按真值判断，而该项默认 `True`，
  显式写 `false` 会被忽略，上传成功后仍然删除本地文件；现在按「键是否存在」赋值，
  `enable_upload_file` / `before_upload_file_zip` / `hash_check` 同样处理
- **没有 file_size 的媒体被当成残缺文件删掉**：部分照片/语音不返回 `file_size`，下载完成后
  与 `0` 比较被判为截断，文件被删除并记为失败；现在只有元数据带尺寸时才校验，
  已存在的同大小未知文件也不会每次重下
- **云端同名同大小被误判为已上传**：之前只比大小就判定「云端已有」并删除本地，内容不同的文件会
  两边都丢；新增 `upload_drive.hash_check`（默认开）在大小一致时再比一次 MD5，不一致则重新上传，
  后端不支持哈希时告警并退回只比大小
- **并行分片失败后从头重下**：`max_concurrent_chunks > 1` 时失败会删掉 `.temp`，几 GB 文件重试
  从 0 开始；现在保留 `.temp` 和 `.temp.json` 进度记录，按区间续传
- **Web UI 删除任务后仍会重试三次**：取消异常被下载包装吞掉并当成普通失败；现在取消会立即
  中止传输（保留已下载分片），任务直接进入「跳过」而不是失败
- **bot 触发的下载被限制成单流**：bot 客户端的 `max_concurrent_transmissions` 从未提升
  （Pyrogram 默认 1），转发媒体 / 直链 / 监听转发这类下载不管 `max_download_task` 设多少
  都严格一条一条传；现在 bot 客户端与主客户端共用同一套传输池计算
- **同名频道目录互相覆盖**：目录按频道标题命名，两个同名频道会写进同一个目录；新增
  `file_path_prefix: chat_id` 层级，未配置时检测到同名频道会打印一次告警

### 变更

- **发布流水线**：普通分支 push 不再生成/覆盖 `X.Y.Z` 版本标签（只有 tag 构建才产出），
  发布 job 增加测试门禁，已存在的 tag 会校验指向的提交、已存在的 Release 直接失败而不是静默跳过
- **依赖固定**：Pyrogram fork 从 `refs/heads/patch` 改为固定 commit + sha256；Docker 构建不再
  使用 `--trusted-host` 关闭 PyPI 的 TLS 校验
- **打包元数据**：`setup.py` 补齐 `packages` / `package_data` / `install_requires`，
  `python_requires` 调整为 `>=3.9`（与 Flask 3.1 / Werkzeug 3.1 的实际要求一致）

## v2.15.2

### 修复

- **新版本提示迟迟不出现**：版本检测结果缓存 6 小时，新版本刚发布时 Help 卡片和 Web UI 会长时间
  显示「已是最新」；缓存缩短到 **15 分钟**，Web UI 每 10 分钟刷新一次提示
- **检测失败没有反馈**：检查失败原来只写 debug 日志；现在同时写 warning 日志，并随
  `/get_latest_version` 返回 `error` 字段，方便定位「GitHub 访问不了 / 限流 / DNS」等原因

### 新增

- **点击版本号立即检查更新**：Web UI 左上角版本号现在是按钮，点一下强制检查并弹出结果
  （已是最新 / 发现新版本 vX / 检查失败原因）；`GET /get_latest_version?force=1` 支持按需刷新

## v2.15.1

### 修复

- **「已完成」操作列显示不全**：v2.15.0 加了「上传」按钮后一行变成 上传 / 复制 / 删除 三个按钮，
  但操作列还是 186px（≤1060px 时 176px），按钮总宽约 186px，最后一个「删除」被表格裁掉一半；
  现在桌面 216px、≤1060px 200px、≤900px（按钮只剩图标）118px，三档都留出余量，
  表格也不会出现横向滚动

## v2.15.0

### 新增

- **「上传中」页签与上传速度**：任务列表细分为 下载中 / 上传中 / 已完成 / 失败。rclone 上传进度
  原来只喂给 bot 进度卡片，现在同步到 Web UI：新页签显示文件名、总大小、上传进度、上传速度、
  剩余时间；顶部速度条同时显示 `↓ 下载速度 · ↑ 上传速度`（没有上传任务时不显示上传部分）
- **「仅本地」一键重新上传**：已完成页签里 `upload_state` 为空（上传失败或只保留本地文件）的行
  新增「上传」按钮，直接把这一个本地文件重新传到云盘，成功后标记变为「已上传 / 云端已有」；
  文件已被删除或未启用 `upload_drive.enable_upload_file` 时按钮不显示或提示原因
- **接口**：新增 `GET /get_uploading_list`（支持 `page/page_size/q`）；`/get_download_status`
  增加 `uploading`、`upload_speed`、`upload_enabled`

### 说明

- 上传进度只存在内存里（上传本身是消息任务生命周期的一部分），重启即清空；完成/失败历史仍以
  SQLite 为准
- 上传速度从 rclone 的 `Transferred: …, x MB/s, ETA …` 行解析，新增
  `utils.format.parse_byte_size()`（支持 `1.5 MB/s`、`12kB`、`0 B/s` 等写法）

### 测试

- 新增 `tests/module/test_upload_stat.py`、`reupload_file` 流程测试、上传列表 / 状态 / 接口测试；
  预览 mock 同步支持上传列表与重新上传，截图更新

## v2.14.0

### 新增

- **新版本提示**：启动后在后台线程查一次 GitHub Release（之后每 6 小时一次，结果缓存在内存里），
  - bot 的 `/help` 帮助卡片底部会多一行「🆕 发现新版本：vX.Y.Z（当前版本 vA.B.C）」+ Release 地址，
    随 bot 语言翻译（en/zh/ru/ua）
  - Web UI 左上角版本号后出现可点击的 `↑ vX.Y.Z` 胶囊，直接打开 Release 页
- **`GET /get_latest_version`**：返回 `current / latest / newer / url / checked_at`，读的是缓存，
  不阻塞请求

### 说明

- 检测完全尽力而为：容器访问不了 github.com、GitHub 限流、DNS 失败都只在 debug 日志里留一行，
  界面和 bot 不会报错，也不会拖慢任何操作
- 不想要任何联网检查可设置环境变量 `TDL_VERSION_CHECK=0`（后台线程不会启动，接口返回 `newer: false`）

### 测试与文档

- 新增 `tests/utils/test_version_check.py`（版本比较、TTL、断网静默、开关），
  bot 帮助卡片与 `/get_latest_version` 的回归测试；预览页 mock 也返回一个「有更新」的响应用于截图
- README：Web UI 功能、bot 说明、接口表补上新版本提示与开关

## v2.13.2

### 修复

- **长列表里鼠标滚轮失灵**：列表容器 `.table-scroll` 设了 `overflow-x: auto`（另一轴因此被计算成
  `auto`）又配了 `overscroll-behavior: contain`，指针停在表格上时滚轮被容器吞掉，必须把鼠标移到
  列表外页面才会滚动；改成只 `overscroll-behavior-x: contain`，垂直滚动重新链到页面，
  横向滑动依旧不会触发浏览器前进/后退

## v2.13.1

### 修复

- **「失败」页签反复报「连接异常：HTTP 404」**：v2.13.0 给列表接口加分页参数时，
  `/get_failed_list` 本身没有查询串，却和 `/get_download_list?already_down=…` 一起
  统一用 `&` 拼接，URL 变成 `/get_failed_list&page=1&page_size=25`，Flask 找不到路由返回 404。
  切到「失败」页签（每 3 秒轮询一次）或删除任务后刷新三个列表时就会触发，现已按是否存在
  `?` 选择 `?` / `&`；预览 mock 也改成只匹配带查询串的地址，避免同类问题再被预览掩盖

## v2.13.0

### 新增

- **下载历史持久化（SQLite）**：完成 / 失败记录从内存（原来各 500 条上限）改为存进
  `sessions/history.db`（可用环境变量 `TDL_HISTORY_DB` 指定路径），**不再有 500 条上限**；
  容器重启、重新部署后历史仍在。启动时自动建表（WAL + `synchronous=NORMAL`），
  数据库不可写时自动退回内存模式并打印告警，不影响下载
- **服务端分页 / 搜索 / 筛选**：`/get_download_list`、`/get_failed_list` 支持
  `page`、`page_size`、`q`（文件名 / 频道 / ID / 路径 / 失败原因）和 `upload_state`
  （`all / local / uploaded / exists`），由 SQLite 直接过滤和分页；Web UI 的搜索框、
  上传状态筛选、翻页、每页 25/50/100/200 全部走服务端，历史很长时也只传输当前页
- **一键清空**：「已完成」页签新增「清空已完成」（只删记录、不删本地文件，两步确认）；
  「失败」页签的「清空失败」保留。两个页签的数量徽章改由 `/get_download_status` 返回的
  `downloading / completed / failed` 计数驱动，不再依赖当前页数据

### 修复

- **「全部重试」只覆盖当前页**：现在一次重试全部历史失败记录（后端 `retry_failed` 允许省略
  `chat_id`），不再只处理当前可见的一页
- **删除任务残留重试记录**：删除已完成 / 失败任务时同步从 `ids_to_retry` 移除，重启后不会再排队
- **单次 `GetMessages` 超过 Telegram 上限**：`ids_to_retry` 重排与失败重试按 200 条/请求分批，
  失败日志也会按批汇总而不是刷屏
- **重试成功后仍留在失败列表**：完成时会删掉同一消息的失败记录，同一条不会再既「失败」又「已完成」
- **移动端卡片重复显示**：≤560px 卡片布局里大小 / 时间 / 路径 / 失败原因被渲染两遍（桌面单元格没被
  卡片布局的 `.table td` 规则覆盖），现在只在文件名下方显示一次

### 文档

- README：Web UI 功能、接口表补充分页 / 筛选 / 清空接口，常见问题补充历史库位置与清理方式；
  预览数据同步支持分页协议

## v2.12.0

### 新增

- **Web UI 重绘与交互升级**：参照 [yetone/magpie](https://github.com/yetone/magpie) 的静谧原生控制台风格重构界面，去除通用模板感；支持浅色（`#F4F4F6` 画布 + 纯白卡片）与深色（`#1A1A1E` 碳灰 + `#232327` 卡片）双主题，顶栏居中分段切换器与行内弹出式药丸按钮
- **任务搜索与上传状态筛选**：主面板新增实时搜索框（按文件名、频道、ID、路径、失败原因过滤）；「已完成」页签支持按 `全部 / 仅本地 / 已上传 / 云端已有` 一键筛选
- **失败队列批量操作**：在「失败」页签接入「全部重试」（按会话重排）与两步确认的「清空失败」（调用 `/clear_failed`）
- **配置弹窗与登录页升级**：配置表单按 Magpie 设置页样式改为圆角白底分组卡片，新增分组快捷切换、关键字筛选、必填 `*` 图例、密码显隐开关、表单/YAML 未保存跨页提示及关闭确认；登录页补全密码显隐与窄屏防重叠排版
- **控制自动刷新**：列表状态栏新增独立的「暂停 / 恢复自动刷新」开关，连接异常时状态指示灯同步切换红点

### 修复

- **窄屏与移动端排版**：`≤560px` 屏幕切换为双行卡片式表格布局，不再隐藏下载进度条与百分比；修复 `901–1060px` 平板宽度下已完成列表文件名列被过度压缩的问题；移动端输入框保持 `16px` 防止 iOS 自动缩放
- **列表实时同步与详情可达性**：修复单条任务暂停后按钮无法自动切回「暂停」、轮询覆盖「确认删除」按钮提示、已完成行不刷新上传状态标记等同步问题；失败原因与保存路径支持键盘/触控点击「展开 / 收起」查看完整内容；错误类 Toast 保持显示直至手动关闭
- **无障碍与后台一致性**：补全主列表与配置弹窗的 `tabpanel` / `progressbar` ARIA 语义，扩大开关热区并改用 `aria-disabled` 保留异步请求时的键盘焦点；`clear_failed` 统一使用 `normalize_chat_id` 归一化 `chat_id`

### 文档与测试

- 重新生成 `docs/ui-*.png` 全部 6 张预览截图
- 新增 `clear_failed` 归一化及新版页面元素回归测试

## v2.11.4

### 其它

- bot 帮助卡片的命令示例改成「命令一行 + 下一行 `#` 说明」：说明里点出具体的群组和范围
  （例如 `/forward https://t.me/c/1111111111 https://t.me/c/2222222222 1 400` 下面注明
  「从群组 1111111111 转发第 1~400 条消息到群组 2222222222」），不再只是「转发消息」
  这种看不出从哪里转发到哪里的短句；说明随 bot 语言翻译（en/ru/zh/ua）

## v2.11.3

### 其它

- bot 帮助卡片的命令示例逐条加上说明（如 `/stop  # 停止当前任务`），说明随 bot 语言
  翻译（en/ru/zh/ua）
- README：「修复清单」折叠后移到文末；同步顶部的「当前版本」、镜像标签规则等过期版本号

## v2.11.2

### 新增

- **bot 帮助卡片增加「命令示例」区块**：卡片底部新增一段代码块，`/help`、`/get_info`、
  `/download`、`/forward`、`/listen_forward`、`/forward_to_comments`、`/set_language`、
  `/stop` 每条命令一行可直接照抄的示例；代码块在手机上可长按复制，标题按 bot 语言
  翻译（en/ru/zh/ua）

### 其它

- 帮助卡片正文抽成纯函数 `build_help_text()`，新增 4 个测试（每个命令都有示例、
  代码围栏完整、Markdown 可解析、中文标题翻译）

## v2.11.1

### 修复

- **bot 帮助卡片的按钮指向上游项目**：`Github` 按钮原本跳到
  `github.com/tangyoha/telegram_media_downloader/releases`，现在指向本仓库
  `https://github.com/QCEnjoyLL/tg-dl`；`Join us`（已失效的群组链接）换成 `BotFather` →
  `https://t.me/BotFather`，方便按需自建 bot 拿 token
- **移动端看不到下载速度**：窄屏下「速度」列和顶部总速度胶囊都会被隐藏，手机上完全没有速度可看。
  现在：≤900px 时在文件名下方显示每条的 `↓ 12.48MB/s`；≤720px 时在列表头显示总速度
  `● ↓ 4.28 MB/s`。暂停/冻结显示 `↓ —`，与桌面端同一份数据，不会再出现两头不一致

### 文档

- 重新生成 `docs/ui-*.png`：移动端截图包含新增的速度显示

## v2.11.0

### 新增

- **断点续传**：以前任何一次下载失败都会顺手删掉 `.temp`，重试从 0 开始——2 GB 的文件在 90%
  被 Telegram 限流一次就白下，容器重启后更是彻底重来。现在失败/中断都会保留半成品，重试（Web UI
  的「重试」或下次启动自动重排）从最后一个**完整的 1 MiB 边界**继续；末尾不完整的分片先截掉，
  保证不会重复写字节。启动时会清理 7 天前的 `.temp`（没人再重试的残留），其余保留
- **下载补丁链收敛为一条**：`get_file` 只包一层；`handle_download` = 截断守卫 → 并行分片 →
  断点续传 → fork 原实现。单文件并行分片（`max_concurrent_chunks > 1`）与顺序下载共用同一套
  失败/清理语义，不再各写一份

### 修复

- **跨文件系统的最终移动卡住事件循环**：`shutil.move` 跨盘时会复制整个文件，2 GB 的文件能把
  bot 进度卡片和 Web UI 卡死几十秒；现在放到线程池执行（`asyncio.to_thread`）
- **`get_file` 守卫把「从偏移继续」当成完整下载**：`offset` 不为 0、`limit` 为 0 的请求（断点
  续传）以前直接走 fork 原实现，流被静默截断时不会重开；现在只有「按范围取」（`limit` 不为 0）
  才放行
- **Web 线程和下载线程同时改 `download_status`**：偶发 `dictionary changed size during iteration`；
  「重试失败 / 删除失败」的清理改为 `loop.call_soon_threadsafe` 投递到下载循环线程
- **长跑内存无界**：媒体组 caption / entities 缓存按会话 LRU 限 64 组，失败列表每会话限 500 条
- **未使用代码**：清掉无用导入和 1 个未使用变量（`proc_cache_forward` 里的
  `business_connection_id`）

### 依赖 / CI

- Flask 2.2.2 → 3.1.3、Werkzeug 2.2.2 → 3.1.9、Flask-Login 0.6.2 → 0.6.3
- CI 增加 `ruff check --select E9,F`（语法错误、未定义名、死导入），保持零告警

### 测试

- 新增断点续传偏移、残留清理、缓存上限、线程安全等用例

## v2.10.3

### 清理

- 删除 `utils/crypto.py`（前端 AES 登录在 v2.6 之后就不用了，模块已无调用方）
- 删除 `utils/file_management.py`（`get_next_name` / `manage_duplicate_file` 早已没有调用点）
- 从 `requirements.txt` 去掉 `pycryptodome`：它只被上面那个模块引用，镜像构建少编译一个 C 扩展
- 同步删掉这两个模块的测试，以及 `tests/test_media_downloader.py` 里遗留的 `mock_manage_duplicate_file`

### 修复

- `format_byte` 把「小于 1 字节」按**位**显示（`0.8b`），所以空闲时顶部速度显示成 `0.0b/s`；
  现在统一按字节显示（`0B/s`、`0.1B`）

### 文档

- README 的「更新日志」整块移到文末（「与上游的差异」之后、「致谢」之前），
  首屏只保留简介、版本徽章、为什么有这个分支和快速开始

## v2.10.2

### 修复

- **`FLOOD_PREMIUM_WAIT` 直接判失败**：Telegram 对免费账号的下载请求会回
  `[420 FLOOD_PREMIUM_WAIT_X]`（「等 X 秒，或者订阅 Premium 解除限制」），
  而 `download_media` 只捕获了 `FloodWait`，这个错误落到通用异常分支 → 文件直接标记失败。
  现在按 Telegram 给出的秒数等待后继续；单文件下载过程中遇到限流也在流内等待并续传
  （最多 20 次连续限流），已下载的字节不会丢
- **顶部速度与列表速度对不上**：顶部读的是另一套全局计数器（只在进度回调时更新、3 秒没有回调
  就归零）。被限速时一个 1 MiB 块要 10 秒以上，于是顶部长期显示 `0 B/s`、列表却显示几十 KB/s。
  现在顶部 = 列表各行速度之和（同一份数据），列表空了自然归零
- 失败原因补充可执行的说明：`FLOOD_PREMIUM_WAIT` 会提示「Telegram 限流（免费账号的下载配额），
  可降低同时下载数、稍后重试，或改用 Premium 账号」

### 说明

- 这类限流是账号维度的（换服务器/线路无效）。并发越高越容易触发，被限速时建议把
  `max_download_task` 降到 1-2、`max_concurrent_chunks` 保持 1，让请求速率降下来

## v2.10.1

### 修复

- **`/download ... N 0`（下到最新）永远跑不完、bot 也没有进度卡片**：v2.9.4 里「空页兜底」改成了调用
  `Client.get_chat_history` 续扫，但那个 API **不支持 `reverse`**，返回的是「最新的消息」而不是
  「offset 之后的消息」。于是反向扫描到达历史末尾后，会拿最新几条消息当作续页，把
  `offset_id` 往回带，从此在同一段历史里来回重扫
  —— `download_chat_task` 永远不结束，`node.is_running` 也就永远不置位
- **空页的正确语义**：`messages.GetHistory` 返回空页就是「没有更多消息了」（空频道从第一页就如此）。
  现在只重试一次（防瞬时失败），仍然为空就结束，不再换 API
- **扫描阶段也显示 bot 进度卡片**：新增 `TaskNode.is_scanning`，扫描历史期间卡片照常刷新
  （任务数、已完成数、正在下载的文件进度都能看到），扫描结束再转成常规状态；
  异常中断时也会退出扫描态，不会把任务永久卡在 `task_nodes` 里

## v2.10.0

### 新增

- **单文件并行分片下载**：Pyrogram 对同一个文件只保持一条顺序流，每次 `upload.GetFile`
  最多 1 MiB，所以单文件速度上限约等于 `1 MiB ÷ 往返延迟`（100 ms 延迟 ≈ 10 MB/s，
  200 ms ≈ 5 MB/s），和带宽无关；此前只有队列里堆多个文件时 `max_download_task` 才有效。
  新增 `max_concurrent_chunks`：把一个文件切成 N 段并发拉取，段与段共用同一条媒体会话，
  不额外建连接/会话/授权，MTProto 直接把请求复用上去
- **默认 1（顺序下载），行为与旧版本完全一致**；网络延迟高时设 4-8 可让单个大文件跑满带宽
- 并行段各自占一个传输槽位，启动时自动把 `max_concurrent_transmissions` 抬到
  `max_download_task × max_concurrent_chunks`（仅抬不降），避免并行段互相排队
- 每个分片仍保留 v2.9.1 的「流提前结束自动续传」语义（按 1 MiB 块边界重开、
  连续 3 次无进展才判失败），失败时同样清理 `.temp` 并交给 `download_media` 重试
- Web UI「并发与超时」新增「单文件并行分片」；改完即时生效（只影响新开始的任务）

### 文档

- README「并发」一节补充单文件/多文件两条提速路径
- README 常见问题新增「下载速度慢，怎么提速」：先分清是单文件慢、队列慢还是线路慢

## v2.9.6

### 修复

- **Web UI「确认删除」按钮被裁掉**：操作列固定 150px，而「暂停 / 继续 + 确认删除」需要 156px，
  表格是 `table-layout: fixed` + `overflow: hidden`，超出的部分直接被切掉
  —— 实测连未进入确认态的「删除」也已经被裁掉 10px。桌面端操作列加宽到 196px
- **窄屏（≤900px）两个操作按钮一起溢出**：操作列只有 104px，却塞着两个带文字的按钮（需要 148px），
  横向溢出 48–72px，删除按钮基本看不到。现在窄屏（含平板竖屏）按钮改为纯图标，
  与原 ≤480px 的策略一致；每个按钮补上 `title`，鼠标悬停可看到「暂停下载 / 删除任务 …」提示
- 操作按钮的可访问名称统一走 `setActionLabel()`，`aria-label` 与 `title` 不再各写一份

## v2.9.5

> Release 自动化上线后的第一个版本。v2.9.4 没有单独发布过，它的全部修复都包含在本版本里。

### 构建与发布

- **构建镜像时自动创建对应版本的 GitHub Release**：版本号统一取自 `utils/__init__.py` 的
  `__version__`，镜像标签、git tag、Release 三者不会再各说各话；Release 正文由
  `scripts/release.py` 从 `CHANGELOG.md` 抽取同名章节并附上拉取命令生成
- 镜像推送成功后才创建 Release（失败不留半成品），已存在的 Release 自动跳过，可安全重跑
- 手动推 `v*` tag 时校验 tag 与 `__version__` 一致，不一致直接失败
- 构建前先校验 `CHANGELOG.md` 有对应章节，避免「镜像推上去了、Release 却失败」
- 镜像注入 `org.opencontainers.image.version` / `.revision` 标签，`docker inspect` 可查版本
- README 增加 Release 徽章，仓库首页即可看到当前版本，并补充「发布新版本」流程说明

### 修复

- 本版本包含 v2.9.4 的全部修复（已下载文件按字节数校验、`file_formats` 支持扩展名、
  配置原子写入、Web 鉴权加固、bot 配置写错文件等），逐条说明见下一节

## v2.9.4

### 修复

- **已存在的文件被误判为「已下载」**：判断条件写成了 `file_size or file_size == media_size`，
  只要目标路径上有非空文件就会跳过；v2.9.0 及更早版本留下的半截文件会因此被永久当成完成品。
  现在只有**字节数完全一致**才跳过
- **`file_formats` 按扩展名配置却整类文件被跳过**：之前拿 mime 子类型比较，`mp3` 实际是 `audio/mpeg`（`mpeg`）、
  `mov` 是 `video/quicktime`、`docx` 是一长串 `vnd.openxmlformats-...`。现在扩展名和 mime 子类型任一命中即放行
- **`media_types` 写成字符串时全部消息被跳过**（`media_types: video` 会被逐字符迭代）：加载和热加载时统一归一化为列表，
  未识别的类型会告警
- **配置写入不再截断文件**：`config.yaml` / `data.yaml` 改为经由 `utils.atomic_write` 原子写入；
  bind mount 场景的兜底改为「复制已写完的临时文件」，磁盘写满等失败不会再先把原配置清空
- **运行期清空 `web_login_secret` 不再立刻解除鉴权**：监听地址只在启动时收敛，
  运行期清空密码会让已暴露在 `0.0.0.0` 的 UI 变成无鉴权；现在保持旧密码并提示需要重启
- **`debug_web` 只在 `127.0.0.1` 生效**：否则会打开 Werkzeug 交互式调试器（网络可达即可执行代码）
- **`/login` 增加失败限速**：同一 IP 连续失败 5 次后锁定 60 秒，登录页会显示提示文案；
  失败记录 15 分钟后过期，公网扫描换 IP 也不会让计数器无限增长
- **仓库不再跟踪 `config.yaml` / `data.yaml`**：两者本来就在 `.gitignore` / `.dockerignore` 里，
  但历史遗留的跟踪状态会让用户把 `api_hash` 等真实密钥提交进公开仓库。仓库改为跟踪
  `config.yaml.example`，首次运行会自动从模板创建 `config.yaml`；如果 Docker 因为宿主机缺少
  对应文件而把挂载点建成目录，启动/退出时会给出明确提示而不是 `IsADirectoryError`
- **bot 配置写错文件**：`stop_download_bot()` 把配置写进了名为 `d` 的文件而不是 `bot.yaml`，
  `/add_filter` 的改动重启后丢失
- **非法 `download_filter` 不再继续建任务**：`/forward`、`/listen_forward` 里过滤表达式写错时，
  之前会照常入队并让每条消息在 `filter.exec()` 里抛异常
- **`get_chat_history_v2` 空页兜底**：把消息 ID 当「跳过条数」，会从最新消息开始跳过成千上万条并下错范围
- **Web `/retry_failed`**：非法 `message_id` 不再退化成「整频道重试」；等待超时改为返回「已提交」而不是「失败」
- **进度卡片**：上传进度为 0 字节时除零、rclone 输出 `N/A` 百分比时解析异常，都会导致进度卡片渲染失败
- **关闭流程**：取消并等待所有后台任务（含 `download_all_chat`），任一关闭步骤失败不再跳过配置落盘
- **工具**：`manage_duplicate_file` 改为分块计算 md5（GB 级文件不再整个读进内存）；
  `extract_info_from_link` 遇到非数字路径会给出可读错误
- **云盘**：aligo 上传失败时不再残留临时 zip

### 构建与发布

- **构建镜像时自动创建对应版本的 GitHub Release**：版本号统一取自 `utils/__init__.py` 的
  `__version__`，镜像标签、git tag、Release 三者不会再各说各话；Release 正文由
  `scripts/release.py` 从 `CHANGELOG.md` 抽取同名章节并附上拉取命令生成
- 镜像推送成功后才创建 Release（失败不留半成品），已存在的 Release 自动跳过，可安全重跑
- 手动推 `v*` tag 时校验 tag 与 `__version__` 一致，不一致直接失败
- 镜像注入 `org.opencontainers.image.version` / `.revision` 标签，`docker inspect` 可查版本
- README 增加 Release 徽章，仓库首页即可看到当前版本，并补充「发布新版本」流程说明

## v2.9.3

### 修复

- **`[-500 TIMEOUT] ... caused by "upload.GetFile"` 反复失败且看不出原因**
  - 根因：Pyrogram fork 的 `get_file` 把异常写进日志后**静默结束数据流**，
    `handle_download` 又把这个异常吞掉、返回 `None`，下载器只能报
    「下载中途中断，未生成文件」。外层重试 3 次、每次再续传 3 次，
    一条 210MB 的文件能卡 10 分钟以上，日志里还只有 `client.py` 的 traceback
  - `pyrogram_guard` 现在会捕获 fork 日志里的真实异常并挂到
    `DownloadIncomplete.cause`；同时给 `handle_download` 打补丁，把
    `DownloadIncomplete` 抛回下载器，不再被吞成 `None`
  - 确认是 Telegram 侧 5xx（如 `[-500 TIMEOUT]`）时不再无意义地重开同一个
    offset，直接带上原因失败；`download_media` 用指数退避重试（网络类错误 10s / 20s / 40s，其他 3s / 6s / 12s）
  - 失败原因写入失败记录：Web UI「失败」页新增**失败原因**列（窄屏显示在文件名下方），
    日志与重试提示也会带上真实原因和排查建议
  - 网络类失败的提示会指出常见原因：服务器到 Telegram 存储节点的链路问题、
    Docker/主机 MTU（可尝试 1400）、出口 IP 被限速、需要配置 `proxy`、或并发过高

## v2.9.2

### 文档

- **隐私清理**：README、`config.yaml` 模板、配置表单提示与预览页里的示例频道 ID、示例文件名
  统一替换为通用的占位数据，文档截图同步重拍，不再出现真实使用场景中的频道 / 文件信息

## v2.9.1

### 修复

- **大文件下载到一半总是失败，并被误报为「文件引用过期」**
  - 根因：Pyrogram fork 的 `Client.get_file` 会把 `upload.GetFile` 的所有异常吞掉、只写一行日志，
    于是 200MB 的文件只收到 5MB 就被当成「下载完成」返回；`handle_download` 把残缺的临时文件
    移正，随后的尺寸校验失败又被映射成 `BadRequest`，日志就变成了「文件引用过期」，
    重试也只是重新拉取消息、继续得到同样的残片
  - 新增 `module/pyrogram_guard.py`：包装 `Client.get_file`，当数据流提前结束（少于 `file_size`）时，
    按 1 MiB 块边界用 `GetFile` 的 offset **自动续传**；连续 3 次完全没有进展才抛出 `DownloadIncomplete`
  - `download_media` 新增 `DownloadIncomplete` 分支：等待后重新拉取消息（可能真是引用过期）再重试，
    日志会写明「只收到 X / 应为 Y 字节」，不再谎称文件引用过期
  - 失败原因写入 `node.last_error` 并随失败记录保存；Web UI 失败页与日志能看出是传输中断而不是引用过期
- 下载返回空路径时增加间隔重试，避免瞬时打满队列

## v2.9.0

### 新增

- **三个任务列表分页**：默认 25 条/页，可选 25 / 50 / 100 / 全部；切换标签会记住各自页码，
  每页条数存在浏览器里（localStorage），任务很多时不再一次铺满整页

### 修复

- **全局暂停后「下载中」列表没有任何暂停迹象**
  - 顶部新增暂停横幅；每行显示 `已暂停` / `单条暂停` 标签；速度和进度冻结，速度显示 `—`
  - 暂停状态也会跟随 `/get_download_status` 同步（其他客户端暂停时本页也会更新）
- **删除任务点了「确认删除」却没有删除**
  - 根因：Web UI 传的是字符串 `chat_id`，而任务字典以 int 为键；字符串键查不到任何记录，
    删除、重试、单条暂停全部静默失效（接口却返回成功）
  - 现在 API 入口统一 `normalize_chat_id()`（数字 ID 转 int，`@username` 保持字符串），
    删除下载中任务会真正设置取消标记并让任务以「跳过」结束
  - 删除按钮执行完会恢复成「删除」，不再残留红色的「确认删除」
- **失败列表点「重试」总是提示「没有匹配的失败任务」**
  - 同一个 chat_id 类型不匹配问题；现在按规范化后的 ID 匹配
  - 失败记录所属频道不在当前配置里时（例如 bot `/download` 直接下载的链接），
    会用临时任务节点重新入队，不再直接放弃
  - 重试失败时会返回具体原因（消息已不可访问 / 拉取失败 / 无匹配记录），不再是笼统提示

## v2.8.2

### 修复

- 远端目录计算改为与平台无关：先把路径分隔符统一成 `/` 再做 `dirname`/`relpath`，
  避免在 Linux（Docker）上处理 Windows 风格路径时目录部分丢失
- `remote_dir` 只有 `115:` 这类裸远端时不再产生 `115://`，重复斜杠统一折叠
- 补充 5 个远端目录映射的回归测试（结尾斜杠、反斜杠、`..`、重复斜杠）

## v2.8.1

### 修复

- **云端明明已有文件却显示「新文件上传成功」**，同时云端文件日期还是几天前
  - 根因：rclone 默认按「大小 + 修改时间」比较。刚下载的本地文件 mtime 是今天，
    远端是几天前，于是每次都被判定为不同并重新上传；而部分网盘（115/OpenList 等）
    按内容哈希去重，保留旧对象，日期就停在几天前，rclone 却仍打印 `Copied (new)`
  - 现在上传前先用 `rclone lsjson --stat` 检查目标：同名且大小一致时直接跳过，
    标记为 **云端已有**（不改动云端文件，也不再浪费带宽）
  - 上传后再检查一次远端：如果服务端去重后保留了旧对象（修改时间明显早于本次上传），
    自动改判为 **云端已有** 并打印警告
  - 大小不同时照常覆盖上传，日志会写明 `different size, replacing`
- **远端目录拼接**：改用 `os.path.relpath`（带兜底）计算相对目录，修复 `save_path`
  带结尾斜杠或反斜杠时远端路径残留本地绝对路径、导致文件被传到另一个目录的问题。
  日志现在会同时打印本地路径和完整远端路径，便于核对。
- 本地文件大小读取失败时不再让上传任务失败，而是回退给 rclone 自行判断。

### 升级后如何确认

日志会明确写出三种结果之一：

```text
remote already has 115:Telegram/频道/2026_04/xxx.mp4 (1.8 GiB), upload skipped
upload new file /app/downloads/频道/2026_04/xxx.mp4 -> 115:Telegram/频道/2026_04/xxx.mp4 success (rclone: Copied (new))
remote kept the older object at ... ; the drive deduplicated the upload, counting it as already existing
```

如果某个文件仍显示新上传、但云端日期没变，看日志里的远端路径是否和你预期的目录一致。

## v2.8.0

### 新增

- **Web UI 品牌升级为 TeleVault**，配新的圆形归档 + 下载箭头 Logo（含 favicon 与登录页），
  页面标题、顶栏、登录卡片同步更新
- **上传结果区分「新文件」和「云端已有」**：
  - rclone 以 `-v` 运行并解析每文件结果：`Copied (new)` → 新上传，`Unchanged skipping` → 云端已有
  - 「已完成」列表的标签改为 `已上传` / `云端已有` / `仅本地` 三种
  - bot 进度卡片的上传统计拆成 `新文件 N` 与 `云端已有 M`
  - 日志同样区分：`upload new file ... success` 与 `remote already has ..., upload skipped`
- 上传成功后删除本地仍然保留（云端已有也视为成功，会删除本地）

### 修复

- `aligo` 上传适配器此前会把同步调用放在事件循环里执行，并把返回值当回调传给线程池
  （必然抛 `TypeError`）；已改为 `run_in_executor` + `functools.partial`

## v2.7.4

### 修复

- 任务列表的 ID 列显示完整 chat id（此前会被截断），列宽同步调整
- 「已完成」标签补上数量徽标，并随任务完成实时更新（不再只有下载中/失败有数字）
- 表格改为顶部对齐：ID 列是两行（消息 ID + 频道 ID），此前垂直居中导致第一行比旁边的文件名高出一截
- 已完成行把「已上传 / 仅本地」状态放到文件名前面，窄列时也不会被省略号吃掉
- 已完成操作按钮「复制路径」简化为「复制」，给文件名和路径让出宽度

## v2.7.3

### 修复

- **全部下载被静默跳过（v2.7.0/2.7.1 表单保存后的配置损坏）**
  - 现象：日志里没有报错，bot 卡片只回「Direct download…」，网页列表一直为空
  - 根因一：早期表单把 `file_formats` 的列表回填成文本 `"['all']"`，保存后变成字符串。
    `_can_download` 把字符串当列表判断，导致视频/音频/文档全部判定为「跳过」
  - 根因二：空的 `chat_id` 被写成 YAML `null`，启动时 `None < int` 抛异常，
    每个频道都只打一行 `Download None error` 就结束
  - 现在：`file_formats` 在加载时统一转成列表（文本写法自动修复并告警），
    `_can_download` 对缺失/异常值一律按「允许」处理，不再静默丢任务
  - 空 `chat_id` 在加载时跳过并给出明确日志，`last_read_message_id` 为空按 0 处理，
    下载循环也会兜底跳过空频道，不再整批失败
- Web UI 表单会忽略 `null`/`None` 的频道，读取时不会显示成字符串 `None`

> 升级到 v2.7.3 后无需手动改配置：启动时会自动修复 `file_formats`；
> 频道如果之前被写成空值，日志会提示，到 Web UI「下载的频道 / 群组」重新填一次即可。

## v2.7.2

### 修复

- **配置面板的 YAML 原文显示不全**：文本框继承了旧的 `flex` 布局，放进新的面板后只有默认 20 列宽，
  右侧大片空白、长行被截断。现在铺满对话框、自动换行，只有文本框自身滚动（不再出现双层滚动条）
- `file_formats` 三个格式项兼容列表与文本两种写法：读取时 `- all` 显示为 `all`，
  保存时 `all` / `mp3, flac` / 粘贴的 `['all']` 都会写成 YAML 列表，避免把 `"['all']"` 当字符串存进去导致过滤失效
- 只有旧版 `chat_id` / `last_read_message_id` 的配置，表单会把该频道回填到「下载的频道 / 群组」里
  （不再显示空白）

## v2.7.1

### 修复

- **旧静态文件缓存导致的空白后台**：浏览器缓存了上一版 `app.js`、HTML 却是新版本时，
  旧脚本会去写已经不存在的元素（`Cannot set properties of null (setting 'textContent')`），
  导致界面一直显示「连接异常」且配置 / 退出按钮无反应
  - 静态资源 URL 加上 `?v=<版本号>`，每个版本换新地址
  - HTML 响应加 `Cache-Control: no-store`，静态资源改为长缓存 + immutable
- 所有 DOM 写入改为空值安全；初始化异常时顶部显示明确提示和「重新加载」按钮，而不是整页静默失效
- 新增页面/后端版本一致性检查，不一致时提示强制刷新
- 数据文件不再被浏览器缓存影响

### 使用提示

升级后如果仍看到旧界面，按一次 `Ctrl+F5`（Mac：`Cmd+Shift+R`）即可。

## v2.7.0

### 新增

- **配置表单**：Web UI 的配置编辑改为带中文解释的表单，已填写的项自动回填，未填写的保持空白，
  按「基础 / 并发与超时 / 文件命名与格式 / 上传到网盘 / 网络 / Web 与日志 / 广告过滤」分组
- 字段级校验：必填、数字范围、选项合法性和逐项错误提示；`media_types` 等复选框至少选一项
- 表单与 YAML 两个标签页：日常用表单，特殊配置可切到 YAML 原文直接改
- 保存时保留 `config.yaml` 里未在表单中暴露的字段（如 `chat.download_filter`、`upload_telegram_chat_id`），
  并按 `chat_id` 保留每个频道的 `last_read_message_id`
- 空值即删除对应配置项；密钥字段继续掩码，未修改不会覆盖

### 修复

- 配置表单部分提交时不再误删未渲染的配置项（`__present` 标记区分「未填写」和「未提交」）
- 任务状态持久化在 chat 列表被表单调整后不会因下标越界丢失

## v2.6.6

### 新增

- Web UI 重新设计：更清晰的层级、明暗主题、移动端适配、键盘可操作与可见焦点环
- 单任务控制：下载中任务可「暂停 / 继续 / 删除」，暂停只影响当前消息
- 配置在线编辑：齿轮按钮打开 `config.yaml` 编辑器，保存时校验 YAML 并原子写入；
  `api_hash` / `bot_token` / `web_login_secret` / `proxy.password` 以掩码显示，未修改不会覆盖
- 退出登录按钮与 `/logout` 接口
- 已完成页显示完成时间、「已上传 / 仅本地」状态，可复制路径或删除记录
- 新增接口：`/pause_task`、`/resume_task`、`/delete_task`、`/get_config`、`/set_config`、`/logout`
- `CHANGELOG.md` 与语义化版本号

### 修复

- 任务完成后仍停留在「下载中」列表（bot 已成功、网页一直 100%）——下载完成会移入「已完成」，
  列表上限 500 条，避免进程长期运行后内存增长
- `/get_download_list` 返回真实 JSON；此前返回 `text/html`，前端解析失败导致列表恒为空
- 已完成任务查询、`total_size == 0` 时的除零 500
- 删除失败记录时同步清理 `ids_to_retry`，重启后不会重新排队
- 重试接口等待真实结果，未匹配到任务时返回失败而不是恒定成功
- 全局暂停按钮的返回值改为真实下一状态，避免按钮标签与实际状态相反
- 任务结束、失败、取消都在 `finally` 中记账，异常不会留下永久「下载中」状态

### 工程

- 测试 job 由 `continue-on-error` 改为必过（`Tests`），修复上游遗留的测试腐化
- 新增 Web 接口、rclone 参数、上传失败删除、任务终态、进度状态等回归测试（82 项通过）
- 明确 `prefers-reduced-motion`、forced-colors、320px 窄屏与 3:1 边界对比度处理

## v2.2.6-fork.1（历史）

- rclone 上传改用 `copyto` + 退出码判定，上传成功才删除本地
- bot 进度卡片限制长度、编辑成功后才写缓存
- 失败任务独立登记，Web UI 可重试 / 删除
- Docker `STOPSIGNAL SIGINT`，停止时正常写回 `data.yaml`
