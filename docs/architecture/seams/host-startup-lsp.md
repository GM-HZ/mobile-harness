# Host 依赖索引与代码导航交付

## 安装范围

依赖锁为 `runtime/harmonyos/dsh/package-lock.json`，DSH 版本为 `0.3.0-rc.1`。装配后以最终布局中的 package.json 和核心模块为输入，构建工具调用锁定的 `@deepseek-ai/dsh-app-boot` 的 `createRuntimeResolution`。不读用户 profile。生成的路径均相对安装目录。

- `installation-scope.patch` 只在当前安装锚点且无跳过的 bundle 时复用 `mh-installation.json`。可选层未装完时缺少的包触发原始扫描。用户 profile、链接目录、插件安装和热更新保留上游解析。非 SEA 目录规范化使用 Node 原生 realpath。
- `index-host.mjs` 用构建机的 Node 解析静态 ESM 导入，不执行被索引的源码。仅记录核心层两个已知模块之间的无属性导入。普通 Host 仅在启动期间使用 `mh-esm.json`。Office 适配优先，其余导入仍走 Node，恢复模式不用静态导入表。AppGallery 裁剪不同，两个索引均排除。
- `mh-plugin-meta.json` 收录普通版核心层的 DSH 包根展示信息。构建机 Node 在 `--expose-internals` 下使用锁定的 DSH 元信息读取器，按最终装配的清单、语言文件和图标生成。可选层和读取出错的条目不入索引，AppGallery 组装时排除该文件。更新 DSH 时用 `installation-meta` 逐项对比完整安装树。
- 变更上游、构建 Node、条件导出、分层或应用补丁后重建索引。用构建工具和真机验证两种解析结果。上游提供安装图预编译接口后，优先换用上游接口。
- 移动配置关闭会话与桌面遥测，两者的底层 `otel` 服务也不挂载。恢复上报前需要一起评估依赖和隐私边界。

## 启动与回到前台

普通包允许主页面在启动画面下先加载 `about:blank`。渲染器准备就绪与本机 Host 完成身份交换、首页检查、Cookie 配置及代理设置可以按任意顺序完成。只有同一个仍挂载的控制器满足全部条件后才导航一次。空白页不会结束启动画面，仍检查固定回环来源与可见正文。AppGallery 保留同意隐私说明后启动、会话就绪再创建页面的顺序。安全模式与手动恢复不重送任务。

启动阶段先以 50 ms 轮询本机状态，8 秒仍未就绪则改为 200 ms。就绪后仅每秒检查退出状态，异常时停止。分别报告认证回环、正文和启动画面移除计时。后台常驻仍由用户选择。平台取消时先回收定时器、监听、电源锁及通知，再按原策略重试。通知停止操作与应用开关使用相同的持久化路径。

[日常真机门禁](../../../gates/README.md#G3-日常使用)分别检查进入后台时的操作、返回后的上下文及已结束会话的重启恢复。关闭常驻时，系统可能暂停调度，不假定任务能在后台按时完成。

## self 上的 LSP

插件管理器仍持有内置 `@mobile-harness/lsp`。仅 self 采用 `HARMONY_LSP_DELIVERY=on-demand`。Store 和显式 lab 配置使用 `bundled`。AppGallery 不开放此入口。Host 的主 TypeScript 副本保留。

1. 在插件管理器启用该 bundle。仅 self 的 `self-lsp-enable.patch` 在 `@deepseek-ai/dsh-plugin-manager` 的 `setBundleEnabled` 写入选择之前调用 `prepare.mjs`。用户禁用后保留已下载内容，启动和恢复时不发起下载。
2. 只从 npm 官方 HTTPS 地址读取 Pyright、TypeScript 和 typescript-language-server 的锁定版本。三个包都以应用权限运行。校验 SHA-512、归档大小、普通文件路径和运行时 SHA-256，不执行 npm 脚本，不获取原生扩展。版本目录与旧可选层分离，校验通过后同目录改名发布。失败时不变更启用选择。进程中断后未发布的临时目录不参与解析。
3. 配置通过已有签名程序清单选择绝对路径 `/bin/node`，不依赖 shell 的 PATH 搜索。语言服务在首次实际查询时启动。用户更改的其他命令继续按现有规则解析。流式子进程保留 Host 工作区路径和上游取消机制。签名 Mate 60 上原先的 socketpair 会导致 Shell 启动失败，改为每个标准流各用一条匿名管道，退出状态另走独立通道。
4. 在 self 上，TypeScript 语言服务另起带 IPC 的进程会收到 EACCES。`self-ts-worker.patch` 将锁定 CLI 的这一个进程工厂改成 Node Worker，仍运行相同 `tsserver.js`，消息走独立通道。构建机排练补丁，并随签名包提供唯一的修改片段和最终摘要。安装器只在 SHA-512 校验后应用一次，再验证修改后的 CLI 与构建机逐字节一致。上游支持传入 Worker 工厂时移除补丁。Worker 与语言服务共享进程权限。
5. 仅按需 TypeScript 服务在 stdio 配置中声明 `MH_LSP_SERVER=typescript`。Host 启动器同时匹配按需 CLI 路径时，省略 CPython 动态模块和 wheel 扩展的双路径绑定，减少 PRoot 路径查找开销。保留原工具的 60 秒时限、标准流、Node 预加载和签名要求。Pyright、通用 Node、Bash 和 MCP 沿用完整绑定。
6. 若旧 profile 已启用而新版本目录缺失，先关闭并重新启用以显式安装。运行时新增接口前，保留此升级限制。上游提供 bundle 准备钩子后迁移该补丁。

## 验收

G1 执行补丁排练、安装器错误与缓存合同、启动超时合同。G2 使用专用 Store 模拟器核对插件安装、禁用与恢复。G3 的 `device-lab-lsp` 验证 Mate 60 self 启用、重启、两种语言的实际定义跳转、关闭后重启和复用。首次下载和已有缓存要分开记录。G4 打开 HAP 内所有 DSH 分块和可选归档核对各变体的入口与语言服务。

## 启动期间的计算

- DSH 先决定插件由哪个包声明。只有安装图中声明方为包内 `@deepseek-ai/*/package.json`、目标为同一安装图中已知核心 ESM 文件时才复用预解析结果。索引不替代 profile 路由和兼容检查。每轮安装图计算内复用目录的规范路径。
- `settings-notifications.patch` 的失效通知只用实时条目计算修订号、删除和事件。读取设置仍合成继承值、覆盖值及脱敏结果。`typert-initial.patch` 只在首次同步枚举时复用启用集合，异步挂载与后续事件重新读取当前状态。
- `web-html-lazy.patch` 在首次转换 HTML 时载入原有 Turndown、GFM 和 DOM 依赖，继续过滤隐藏内容并保留表格。用 `node --jitless tests/contract/host-startup.mjs <解包后的dsh目录>` 验证。

## Office

`HARMONY_OFFICE_DELIVERY` 只允许 self 选用 `on-demand`，也可设为 `bundled` 离线打包。Store 和 lab 配置为 `bundled`，AppGallery 沿用独立裁剪。以当前 carrier 的 `package.json.mobileOffice` 为准。旧版解压的安装器或缓存文件不改变变体。

1. 先检查进程配额。self 按需版用无 JIT 的 Office 进程，必须在独立的 ArkWeb Worker 验证共享内存并执行最小 WASM 函数得到 42。探测失败不下载，回到前台可重试。随包版沿用原生优先、备用 Worker 次之的探测顺序。
2. self 保留引擎包装代码、清单和许可证。只在能力验证通过后检查两个文件。首次缺失或损坏时，应用提示下载大小，从固定的 npm HTTPS 地址取约 45.85 MiB 的 `@deepseek-ai/libreoffice-kit-wasm@0.2.4`，不上传文档。既有完整资源验证通过即可离线复用。此路径不接收用户自定义地址、安装脚本或原生程序。
3. 单进程并发请求共享一次安装。限时 180 秒，拒绝重定向和超长响应。先验证整包 SHA-512，再按签名清单中的固定区间流式提取 `dsoffice.data` 和 `dsoffice.wasm`，不使用 tar 内的路径。两个文件的长度和 SHA-256 全部正确后才逐文件原子替换，异常时清理临时目录。中断重试重新验证两者，再初始化 Worker。安装时需预留约 190 MiB 空间，另计转换临时文件。
4. 升级需同时核对 npm lock 与 `packages/bundles/mobile-office/assets.json`。G1 用小型归档验证准备、失败、重试和并发，G4 检查 HAP 全部分层。真实转换须验证 PDF 文件头，不能用资源下载成功或设备不支持代替。

### 按需版转换边界

- 模型调用上游 `document_convert`。Kit 的 `discoverRuntime` 和 `ConversionError` 沿用上游导出，发现引擎不触发下载。安装目录、版本和缓存由应用管理。资源放在当前 carrier 的 `@deepseek-ai/libreoffice-kit-wasm/assets` 下。网络失败后下次请求重试，已通过摘要校验的文件保留。离线复用只指转换资源，云端模型仍需联网。
- `OfficeViews` 仅在 self 按需版的普通会话监听应用私有的 `mh-office` 目录。无请求时不创建 Web 实例。每次探测或转换有独立的随机路径和临时回环端口，签发文件原子发布，文件删除、进程断连或渲染退出时释放视图。临时页面使用无痕模式，禁用文件访问，不提供原生 JS 桥。
- Kit 保留文档检查、文件访问、字体选择、队列、取消和输出校验。构建时核对 Kit 的源文件 SHA-256，提取同一版本的转换与渲染函数。仅独立引擎 Worker 和其子线程允许 Emscripten 生成调用函数。页面和 Worker 限于本次回环来源，服务器只提供固定端点，不接受文件路径。文档数据不发给下载站。
- 真机门禁 `device-lab-office` 验证实际 PDF、工具参数、WASM 返回值和请求清理。`installed` 代表新安装，`cached` 代表重新校验并复用磁盘文件，`active` 代表复用已打开的转换器。不可把任一项当成其他项的证据。

## 普通包的日常使用

- 原生 Host 先加载 `dsh-harmony-activity.cjs` 并收起 V8 回收入口。DSH 正常模式通过公开插件注册订阅 `session/event` 与 `session/disposed`。启动或轮次结束后空闲至少 6 秒、JS 堆较上次回收后多出 64 MiB 才异步回收，两次间隔至少一分钟。新轮次取消等待，手动回收失败交还 V8。
- 首个进行中的轮次创建空标记 `alpine/tmp/mh-active-turn`，最后一个结束或注销时清除。Host 重启时清理遗留标记，重放历史不创建标记。常驻关闭时，普通页面退后台按标记申请一次短时任务，上限取系统授权与 45 秒的较小值。只在授权期间每秒检查结束状态，结束、回前台、销毁、超时或系统回收都释放。没有授权时沿用原恢复路径，不能承诺锁屏或被系统杀死后继续执行。
- 系统返回优先处理登录、设置子页等原生界面。普通本机页面仅在收到返回时检查 DSH 弹层、侧栏遮罩、右面板。对话框交由上游 Escape 处理，不代点审批或强制关闭。聊天根页退到后台，不回退登录历史。安全模式和 AppGallery 沿用原生处理。升级时核对 `data-shortcut-modal`、`data-sidebar-mask`、`data-sidebar-right-toggle` 及真实按键行为。

## 普通包的内存回收

- `EntryAbility` 通过 `WebMemory` 在后台停留 2.5 秒后请求 ArkWeb 释放可回收缓存，主动请求间隔至少 60 秒。切回、销毁及时取消，系统内存告警优先。持续后台或严重压力才选 critical，其他压力用 moderate。仅处理已有普通 Host 的页面。缓存请求成功不代表已经返回了特定数量的内存。
- `dsh-harmony-office.cjs` 复用逻辑转换器。初始化完成或最后一个调用完成后空闲 15 秒即发出 dispose，等子进程关闭后才能在下次使用时重连。等待连接和执行中的调用共用占用计数。并发重连共享同一个启动过程，不重放已发送的请求，不清空下载或字体缓存。
- G1 使用手动时钟测试取消、重叠、重连与销毁。G3 日常任务记录系统回收请求数、实际各进程 PSS 及回前台行为。文档转换核对 PDF 和同一个 worker 的正常回收。后台能力与限制见[后台与分发评估](../../work/2026-12-13-background-release.md)。

## 0.5.12 · 连接恢复

- `BackgroundKeeper` 区分用户偏好与系统实际授权，挂起、启动失败、系统取消与重试中均不算生效。只有未说明原因的系统取消最多重试一次。用户取消、删除通知即同步保存关闭。未开启常驻的设备不申请通知权限。短时保护仅在退后台时针对已开始的轮次申请，不保证系统稍后挂起时仍能补申请。
- `dsh-client.patch.yml` 通过上游 connection 插件配置 `recovery.followBrowserNetwork=false`。本机回环连接独立于外部网络状态，不改 trustedHosts、身份验证、云端模型连接、重试时限和任务重放策略。断网可能终止云端轮次。重连后先取已有事件，外部写入的结果不明时由用户核对。
- 启动时只读明确的布尔真值，普通模式就绪再恢复请求。安全模式和 AppGallery 不自动启动常驻。系统拒绝或挂起不会修改用户偏好。
- 系统挂起导致后台回收定时器超过 4 秒才执行时，丢弃本次主动回收。销毁、切回前台后旧代回调失效。

### 首轮云对话与图片库

首轮云请求可能早于页面就绪后的可选层解包。普通 HAP 中 pi-ai 引入的 openai 包属于核心层。Sharp 和 libvips 的 guest 绑定由 HAP 原生库提供。保留 npm 输入与旧基线的字节比对，解包层跳过这两个原生文件，避免工具先行时覆盖已存在的挂载位置。G4 直接核对 HAP 两份原生库与内层 ZIP。G2 全新安装后立即跑文件和会话，不预热可选层。

## 网页抓取的初始化顺序

无 WASM 时，先注册随包 HTTP/1 解析器，再用锁定的 Undici 初始化共享调度器，最后安装 fetch 兼容层。否则读取 Node 的网页构造器会预先建立内置调度器，实际请求仍依赖 WASM。已有调度器及后续代理设置归应用管理。用 host-modules 检查顺序，用 extensions-session 验证 web_fetch 正文。
