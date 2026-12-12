# Mate 60 启动耗时与按需交付评估

## 结论

保留普通包的离线工作区和完整工具能力。优先处理依赖重复。下一步建议在 self/lab 对 LSP 做可选安装试验，AppGallery 评估平台提供的功能模块分发。本轮保留随包功能，没有引入下载器或开放新的安装权限。本地推理继续冻结。

[合并后记录](../evidence/device-lab/20261212-main-0.5.2-g3.json)和[本轮测量](../evidence/device-lab/20261212-host-startup-build85.json)分别对应原始版本和优化后的候选。对照使用同一台 Mate 60、保留数据的 self 包、正常模式和相同页面就绪条件。每次停止应用后重启，五轮均不重新解包。时间取每轮的起止差再求中位数。

| 指标 | 0.5.2 build 83 | build 85 |
| --- | ---: | ---: |
| 启动原生 Host 到回环就绪 | 9.056 秒 | 4.818 秒 |
| 应用进入前台至回环就绪 | 9.280 秒 | 5.054 秒 |
| 应用进入前台至页面有正文 | 10.623 秒 | 6.529 秒 |
| 启动后第 20 秒主进程 RSS | 554.8 MiB | 363.2 MiB |
| 宣告 Web 服务前的模块加载次数 | 5,768 | 1,397 |
| 签名 self HAP | 620.25 MiB | 539.64 MiB |
| 未签名 Store HAP | 611.69 MiB | 531.08 MiB |
| 未签名 AppGallery APP | 166.86 MiB | 104.90 MiB |

基线五轮使用[同日 build 83 的记录](../evidence/device-lab/20261212-v0.5.2-build83-performance.json)对应的原始计时。定位时另跑三次 build 83，Host 耗时 12.739、8.841、8.862 秒。第一轮文件读取慢，原样留存。临时诊断包 build 84 只用于归因。build 85 恢复正式 Host 入口。RSS 包含原生和运行时内存，未对设备温度和系统页缓存做控制，也未测量首帧、长时间内存或全新安装耗时。

## 9 秒花在哪里

1. 主线原生 Host 的一次采样中，JS 启动后 169 ms 已导入 CLI，7,802 ms 宣告 Web 服务，7,986 ms 完成 profile 装配，8,443 ms 完成回环认证并验证首页。其余开销还包括进入 JS 前的原生初始化和 ArkTS 轮询。Web 宣告本身不足以判定就绪。
2. 临时诊断包在进程内采样。进入 profile 之前只用了 222 ms。12,055 次相对导入解析累计约 2,032 ms，1,248 次包解析约 411 ms。ESM 编译、路径规范化和 URL 转换在 CPU 样本中靠前。这些耗时有重叠，采样会引入额外成本。
3. 锁图中 68 个 DSH 包固定依赖 Zod 4.6.6，其中一个只面向 macOS。普通 HAP 中 67 个不同路径各带 518 个文件，合计 34,706 个。Node 按模块路径区分实例，导致相同的模块图反复解析、编译和初始化。根目录 4.6.7 仍有其他消费者。
4. 打包阶段保留两个版本，在 DSH 作用域共享一份 4.6.6。升级迁移见[发行手册](../architecture/release-runbook.md#host-依赖布局与升级)。普通包逐文件比对显示 67 份内容一致，其他 24,197 个 DSH 文件的路径和内容未变化。分块和可选层合计减少约 69 MiB，旧版 PRoot 启动源码压缩缓存随之减少约 11.5 MiB。
5. 三种包均从压缩包提取真实依赖和调用方清单，在全新临时目录用桌面 Node 的 JITless 模式验证 67 个调用方的 ESM、CommonJS 解析、版本、单例与有效和无效输入。手机验收走覆盖升级。共享单例也会共享 Zod 的全局配置，未来升级需要检查全局错误映射和注册表的使用。

## 安装包的构成

按 build 85 签名 self HAP 的 ZIP 条目实际占用计量。按两位小数显示，表内互斥。解包后占用与下载体积不同。Store 不含 self 的专用工具。AppGallery 使用独立原生包，不能按此表估算。

| 内容 | MiB | 当前用途 |
| --- | ---: | --- |
| 原生 libnode | 107.57 | DSH Host、会话、Web 服务和原生 Worker |
| Alpine Node | 92.70 | 工作区 Node 命令与 musl 生态 |
| DSH 核心八个分块 | 47.82 | 启动依赖、内置插件和客户端 |
| 可选层 | 95.97 | 页面显示后延迟解压，安装时已下载 |
| Office Python 环境 | 39.49 | 预置 CPython 3.12 ARM64 musl 依赖 |
| GitHub CLI | 39.05 | Forge 及命令行 |
| 绑定到工作区的 libvips | 17.85 | 图像处理 |
| HarmonyOS 语音原生库 | 15.91 | 语音组件，本轮未启用或测试 |
| 旧 PRoot 启动源码缓存 | 6.77 | 兼容启动路径，非正常 Host 启动所需 |
| PTC 独立层 | 1.93 | 便携编译器与执行入口 |
| 其余工具、运行库、资源、归档头与签名 | 74.59 | 包括 shell、pnpm、搜索工具、应用和合规材料 |

## 哪些能后装

普通 Store 是本项目定义的发行形态，与 AppGallery 原生包分开评估。华为的[应用审核指南 3.13](https://developer.huawei.com/consumer/cn/doc/App/50104/)限制从其他来源取得会修改应用功能的代码。根据[模块配置说明](https://developer.huawei.com/consumer/cn/doc/harmonyOS-guides/module-configuration-file/)和[HAP 分发说明](https://developer.huawei.com/consumer/cn/doc/harmonyOS-guides/hap-package/)，可评估把功能装进同一 App Pack 的 feature 模块，使用 `deliveryWithInstall: false`。仍需整包提交，参考[按需模块更新说明](https://developer.huawei.com/consumer/cn/doc/harmonyos-guides-v5/store-faq-28-V5)。当前项目尚未验证目标设备和渠道的按需获取、签名、模块资源路径或审核结果。

下面的数值是候选文件的压缩占用，部分属于上表的同一层，不能与上表相加。它们不代表已实现的净减包量。

| 组件 | 可观察的体积 | 建议和限制 |
| --- | ---: | --- |
| LSP | Pyright 3.89 MiB，专用 TypeScript 3.68 MiB | 首个 self/lab 候选。保留最小注册信息，按用户启用下载已固定版本的纯 JS 依赖。现有配置写死两个语言服务路径，须先把路径切换到已验证的版本目录。保留核心层其他消费者使用的 TypeScript。 |
| Inspector、Forge UI、LiveShare | 4.93、0.54、0.47 MiB | 先检查是否在启动时直接导入或由 profile 静态引用。仅在缺包仍可启动且可恢复的前提下拆分。有原生依赖或 Worker 入口的部分仍需适配。 |
| Office 转换 | LibreOffice WASM 包 44.45 MiB | 文件含可执行逻辑。保留文档预览与转换的区别。普通包先验证按需安装前后 Worker 的加载路径、首次转换及离线行为。AppGallery 当前已经排除这个包。 |
| GitHub CLI | 39.05 MiB | 原生程序通过签名 HAP 绑定在 /usr/bin/gh。只拆 Forge 界面不会省掉 CLI。若要移出普通安装包，需要验证受支持的签名模块、安装状态及绑定路径，保留基础 Git。 |
| Office Python | 39.49 MiB 中约 28.51 MiB 是名称含 .so 的文件 | 需要按完整 wheel 依赖闭包区分纯 Python 和本机扩展。不能据下载成功推断扩展可导入。先真机验证 ABI、导入和文档读写。 |
| 图像与语音 | 可选层 Linux Sherpa 12.89 MiB、libvips 7.79 MiB、Sharp WASM 3.45 MiB | 先查原生适配和上游 fallback 是否都需要。不同 ABI 和执行路径不等价，不能直接相加视作可删体积。语音及本地推理相关线本轮仅盘点。 |

[本机覆盖层合同](../architecture/seams/native-overlay.md)规定了普通包中原生工具的绑定方式。[AppGallery 的 profile](../../packages/bundles/mobile/appgallery.patch.yml)已关闭插件管理入口。普通包的 PluginManager 能力和 self 专用工具不能直接套用到 AppGallery。外部分发的纯 JS 插件同样可能改变应用功能，不能仅凭文件后缀判断渠道许可。

## 本轮验收边界

- Mate 60 的 self 从 build 83 经诊断包 84 覆盖到 85，保留 86 个工作区目录。G3 的 verify、exec、overlay、coding 均通过，模型调用使用云端。手机上没有执行全新安装或远程下载插件的测试。
- 隔离模拟器的 Store build 85 通过四项 G2。除了启动预算，使用本机 Git 夹具验证了固定版本的 JS 插件安装和升级、随包 LSP 的禁用与重启后恢复、插件崩溃后的安全模式与回滚。LSP 的离包下载与首次启动仍需另测。
- G0、G1 和[三个变体的本地 G4](../evidence/release/0.5.2-0a67a18f956d6bc687d63fabe8066ab94c96cde9.json)通过。G4 仅验证本地产物与配置，未覆盖 AppGallery 云签名、渠道审核和分发。

## 建议的试验完成条件

- 自建版先用 LSP 测试。显式选择来源，清单固定版本、大小、摘要、依赖和支持的 Host 版本。插件在 Host 权限内运行，展示来源和权限影响。保留各自许可证。
- 下载到临时目录，校验可信清单和内容，验证路径，再原子切换。保留上一版用于恢复。断网、空间不足或校验失败都不能破坏原版本。未安装时基础会话、编辑、Bash 和安全模式应能离线启动。
- 新安装、升级、恢复旧版、禁用后重启、卸载、损坏回退都需要覆盖。分别验证真实语言服务收到请求、原生依赖可执行、插件崩溃可回滚。仅通过插件开关检查不能证明上述能力。
- 本次没有拆包上线或向 AppGallery 上传。候选能力需要按项目功能冻结规则单独评估和解锁。
