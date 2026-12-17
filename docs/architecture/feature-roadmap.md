# 能力矩阵与新增功能的落点

> **当前阶段：功能锁定（feature freeze），目标"第一可用版本"。**
> 本文件保留为能力现状与未来扩展的参考；冻结期间不新增能力，只修 bug/稳定性/体验/性能。
> 解锁新功能必须先更新 `docs/work/` 的阶段说明并经确认。

本文件描述**当前能力状态**与"新功能该加在哪里"。状态随实现变化时在同一提交更新。

## 1. 能力矩阵

每个 ID 代表一个需要独立做升级决定的行为或边界。按[升级规范](upstream-upgrade.md)逐项对照，去向见[逐版变更记录](../work/dsh-upgrades.md)。ID 永久保留其含义。

✅ 有对应实测，🔶 仅覆盖所列范围或仍需专项验证，⏸ 暂停或范围外，❌ 不支持。状态描述历史上达到的边界。**验收入口只说明如何检查，候选是否通过以当次证据为准**。普通包指 self、Store、lab，AppGallery 单列差异。`人工` 表示还需对应操作或审查，`—` 表示本阶段无正向验收。带参数占位符的探针须按[门禁手册](../../gates/README.md)单跑，`mate60-proot-exec` 分别由真机 `exec` 和 `overlay` 套件调用。

| ID | 能力 | 状态 | 适用范围 | 升级后须核对的行为与边界 | 验收入口 |
| --- | --- | --- | --- | --- | --- |
| host | Host 与工作区 | ✅ | 全部 | 原生 Node 运行 DSH。普通包保留独立 Alpine Node。核对实际版本、扩展加载、无 JIT 启动与普通 Host 的空闲回收。 | host-regressions host-modules nightly-native-addon device-lab-verify |
| node-build | 原生 Node 构建 | 🔶 | 构建 | [构建输入](../work/2026-12-13-059-dsh-030.md)与源码、许可及库摘要一致。新编译库单独验签和真机复验。 | adaptation-verify release-evidence 人工 |
| startup | 启动与解包 | ✅ | 普通包 | [索引及分层](seams/host-startup-lsp.md)与当前包匹配，升级和切换变体不复用错误层。分报回环就绪与聊天可用。 | startup-warm-budget host-regressions device-lab-verify 人工 |
| recovery | 启动恢复 | ✅ | 普通包 | 坏插件触发安全启动，恢复页能禁用或回滚，原配置和会话可读。 | nightly-recovery 人工 |
| settings | 设置与声明 | 🔶 | 全部 | [恢复和版权入口](seams/web-settings-injection.md)按变体展示，DeepSeek 许可可读。AppGallery 隐私入口独立。 | host-contracts 人工 |
| account | 账号与云模型 | 🔶 | 全部 | 登录态保留，模型目录、账号授权与会话选模一致，沿用用户的默认模型和推理设置。 | emulator-account device-lab-coding 人工 |
| http | 网络与网页 | 🔶 | 普通包 | 无 JIT 的 HTTP/1 保留代理、请求体和错误语义，先于网页兼容层初始化随包调度器。 | host-modules extensions-session emulator-web-tools |
| sessions | 会话持久化 | ✅ | 普通包 | 升级后旧会话可打开，续聊上下文正确，重启后仍可读。持久化失败不得覆盖已有会话。 | device-lab-daily host-contracts 人工 |
| context | 长对话 | 🔶 | 普通包 | 摘要和溢出恢复保留当前输入，重启可续聊。[本机环境说明](seams/mobile-files.md)仅向本机 Agent 提供目录范围和已验证用法，未知能力保留验证空间。 | emulator-compaction emulator-compaction-overflow host-contracts mobile-files-session |
| history | DeepSeek 官网历史 | 🔶 | 普通包 | 上游设置入口及导入规则。无手机专属引导、重导去重和后台同步承诺。保留已导入会话。 | 人工 |
| background | 前后台与长时任务 | ✅ | 普通包 | 常驻默认关闭，开启时需通知权限。历史验证桌面 35 分钟心跳与 60 秒锁屏，通知停止按钮待验。持续后台 2.5 秒后请求 ArkWeb 回收可释放的缓存。常驻未生效时仅活跃轮次请求短时执行，系统挂起可回退，用户停止不自动拉起，分开记录后台完成与返回后完成。 | host-regressions device-lab-daily emulator-background-schedule 人工 |
| drawer | 侧栏和窄屏操作 | 🔶 | 普通包 | 抽屉遮罩、收起后点击和减少动效可用，系统返回按弹层、侧栏、右面板、聊天根页逐层处理。 | host-regressions host-contracts extensions-discover 人工 |
| home | 用户目录与项目隔离 | ✅ | 普通包 | [桌面路径](seams/mobile-files.md)与既有用户目录一致，普通 Host 从浏览、注册到执行统一校验项目根，本机目录切换也须在受管范围内，项目 .dsh 隔离，Host、Bash 和 MCP 能读取各自授权的文件。 | mobile-files mobile-files-session extensions-session |
| attachments | 对话文件与草稿 | 🔶 | 普通包 | 原件有回执且存在才交给工具，本地未发送附件按会话隔离，重启、撤销和缺失文件均可处理。 | mobile-files mobile-files-session 人工 |
| images | 图片上传与发送 | 🔶 | 全部 | 核对原件、缩放、透明图片和损坏样本的上传回执及发送状态。相册格式须按设备验证。 | mobile-images appgallery-images 人工 |
| transfer | 手机文件流转 | 🔶 | 手机 | [系统选择器和分享](seams/mobile-files.md)仅处理授权 URI，确认归属后添加，取消后清临时副本。 | 人工 |
| exec | 包内签名程序与脚本 | ✅ | 普通包 | [Mate 60](../evidence/device-lab/20261126-mate60-1.0.0-g3-recheck.json) 验证包内 Node 运行工作区 JS、Python 原生库和签名 jq，按变体核对结果与退出码，命令数据和退出诊断分流。 | host-regressions mate60-proot-exec |
| exec-copy | 工作区原生文件 | 🔶 | self | [改名副本](../evidence/device-lab/20261212-main-self-build80-mate60-g3.json)按签名原件、调用名和参数的原断言验收。其他原生文件需单验。[历史复验](../evidence/device-lab/20261127-v1.0.0-mate60-self-g3-exec.json) | mate60-proot-exec |
| guest-tools | 工具安装 | 🔶 | self | 固定版本 jq 的包校验、签名执行和实际输出。self 启动时按内容核对 Python 路径文件，把锁定 wheel 的 107 个本地库原样交给 HAP 签名，按图片、XML、表格、数组、数据帧、DOCX 和 PPTX 各自的结果判断可用性。受管 Bash 复核本地 Git 克隆、离线 pnpm 导入和项目或已安装 LSP 的 tsc。受管 Node 在系统拒绝 RSS 时仍报告 V8 堆，缺项为 null。受管 Alpine Node 的三条标准流使用单向管道，独立核验同步、异步与默认测试隔离。额外双向通道和 IPC 不在该适配范围。 | workspace-tools workspace-tools-session mate60-proot-exec |
| libraries | 动态库覆盖 | ✅ | self、lab | [工具锁](../guest-tools-lock.json)的 libraries 与 HARMONY_GUEST_LIB_GROUPS 一致，原生命令能加载所需库。 | mate60-proot-exec variant-self-check |
| native-extensions | 签名原生扩展 | ✅ | self、lab | 构建期 extensions 清单和 [overlay](seams/native-overlay.md) 可用，实际调用 Node 扩展并核对返回值。 | mate60-proot-exec nightly-native-addon |
| unsigned-libs | 任意未签名共享库 | ❌ | 全部 | 运行时任意 .so 加载不在支持范围。签名扩展的验收只适用于随包内容。 | — |
| approval | 工作区写入与审批 | 🔶 | 普通包 | Mate 60 的 Landlock 返回 ENOSYS。文件工具可编辑，缺强制沙箱时 Bash 默认拒绝，仅允许批准的命令执行一次。验证 Diff、拒绝、撤销。[记录](../evidence/device-lab/20261126-mate60-1.0.0-g3-recheck.json) | device-lab-coding |
| ptc | PTC 与 Workflow | 🔶 | 普通包 | 受限 worker 保持文件边界、审批归属、回调和退出清理。链接能力测试仅覆盖环境前提。 | host-modules emulator-ptc-boundary emulator-ptc-approval emulator-workflow |
| inspector | 调试工具 | 🔶 | 普通包 | 按授权开放 Inspector 代理，停用后连接和入口撤回。 | nightly-inspector-availability nightly-inspector |
| skill | Skill | 🔶 | 普通包 | 内置、项目和插件提供的技能按[优先级](seams/extensions.md)发现，热更新、隔离、撤回可验证。 | extensions-session extensions-market |
| plugins | 插件与 pnpm | 🔶 | 普通包 | 保留来源和信任确认、显式超时及取消。核对纯 JS 包安装、升级、回滚、卸载和配置还原。社区 dshmarket 另验包管理、联网目录和加载后的云对话。 | extensions-market extensions-discover nightly-plugin-git-update 人工 |
| plugin-list | 插件列表与自动化 | ✅ | 普通包 | [安装元数据与响应](seams/extensions.md)匹配实时状态，保留受保护项，核对并发查询预算。 | installation-meta entry-performance |
| mcp | MCP | 🔶 | 普通包 | Node、Python 3 stdio、本地已安装包的 npx 入口与 Streamable HTTP。验证注册、调用和撤回，无通用 npx 下载或 uvx。 | extensions-session nightly-mcp-stdio |
| lsp | 代码导航 | 🔶 | 普通包 | [LSP](seams/host-startup-lsp.md) 默认关闭。self 首次启用下载锁定包并可复用，Store、lab 随包。仅按需 TS 服务省略 Python 扩展映射。验证 TS 和 Python 跳转及启用状态恢复。 | device-lab-lsp nightly-lsp-bundle |
| office | 文档转换 | 🔶 | 普通包 | [Office](seams/host-startup-lsp.md#office) 在 self 按需，Store、lab 随包。转换进程空闲 15 秒后释放，下次使用重开。Mate 60 self 核对 DOCX 转 PDF 和进程退出，其他格式及随包版单验。 | host-regressions device-lab-office emulator-office |
| forge | GitHub 与 Forge | ✅ | 普通包 | [账号及命令桥](seams/forge-upstream-seam.md)沿用随包启动器。曾通过真实私有 PR 验收，凭据与公网操作按授权另验。 | emulator-forge-account emulator-forge-github 人工 |
| liveshare | LiveShare | 🔶 | 普通包 | [共享会话](seams/liveshare-upstream-seam.md)保持权限隔离。本地和中继夹具通过，真机与公网 Relay 待验。 | emulator-liveshare-browser emulator-liveshare-relay host-modules |
| voice | 语音输入 | 🔶 | 普通包 | [SenseVoice](seams/speech-upstream-seam.md) 保留设备识别默认值，尊重显式选择，复验录音和回填。 | emulator-voice-input 人工 |
| remote | 远程主机 | 🔶 | self、lab | HTTPS 同源直连，仅持久化元数据。SSH 隧道、断线续接和真机待验。 | remote-hosts-contract 人工 |
| community | 社区自用安装 | 🔶 | self | [本地签名与校验](../community-install.md)。G4 核对未签名包。签名、同身份升级和工具运行需分别验收。 | community-hap release-evidence 人工 |
| variants | 安装包与变体 | ✅ | 构建 | 按[变体定义](../../variants/)验包。Store 排除自建工具和 overlay，self 保留签名工具，lab 独立核对，记录体积和摘要。 | build-store-shape variant-store-check variant-self-check release-evidence |
| appgallery | AppGallery 原生版 | 🔶 | AppGallery | [独立包名和受限配置](seams/appgallery-native-host.md)，隐私、原生图片和搜索按该变体验证。发布演练只能证明包结构。 | appgallery-images appgallery-search release-dry-run 人工 |
| local-inference | 本地模型推理 | ⏸ | 冻结 | 不装模型、不运行推理或包含该路线的组合测试。self 和语音识别继续维护。 | — |
| terminal | PTY 与终端 | ⏸ | 延期 | 平台无 /dev/ptmx，不承诺交互终端。 | — |
| desktop | 桌面专属环境 | ⏸ | 范围外 | GUI 操控、容器、systemd、dbus 不在支持范围。 | — |
| jit | Node JIT | ⏸ | 全部 | 保持无 JIT 运行。需要 JIT 的依赖须另行评估。 | host-modules |
| device-lab | 真机自动化 | 🔶 | 验收 | USB 在线、解锁与空闲检查，手动调度七项真机验收。CI 调度待接入。 | device-lab-verify 人工 |
| ci | CI 工作流 | 🔶 | 验收 | 本地核对工作流接线，runner 实跑另留证。 | workflow-check 人工 |

## 2. 新增功能的落点（按类型）

### A. 增加一个签名库/扩展
1. `docs/guest-tools-lock.json`：`libraries[]` 或 `extensions[]`（group/base/archive/sha256/files）；
2. `python3 scripts/adaptation/inventory.py`；G4 `variant_check` 会检查体积预算；
3. 真机使用 `tests/smoke/mate60-proot-exec.py --target <usb-key> --probe native-overlay`，模拟器使用对应 G2 用例。

### B. 适配与验证

- 上游 npm 包小修按[包级补丁规则](../../patches/AGENTS.md)处理。替代已有运行时改写时一并删除旧改写，按[收敛清单](patch-convergence.md)更新锚点与迁移状态。
- 需要启动前改写时先核对[框架的分层决策](framework.md)，再按 [Host 规则](../../packages/dsh-host/AGENTS.md)补合同与回归守卫。
- 上游在手机上无法原样工作时，按[兼容层规则](../../runtime/harmonyos/compat/AGENTS.md)登记消费者、决策和行为门禁。
- 新用例按[门禁规则](../../gates/AGENTS.md)生成注册表，先本机验证再纳入 nightly。[探针规则](../../tests/smoke/AGENTS.md)覆盖设备选择和清理。

### C. 上游 bundle/plugin 能力
优先把上游 bundle 挂进 mobile profile，而不是在 host overlay 里重写；参考 forge
（`patches/forge-github-guest-runner.patch` + `__harmonyPackagedShell`）。

## 3. 动态 dlopen 待办（独立项目，当前不支持）

运行时任意未签名 `.so` 的 dlopen 仍是 ❌。要做成需要用户态共享库加载器；按以下顺序拆项：

| ID | 事项 | 验收 |
| --- | --- | --- |
| D1 | `LD_PRELOAD` 拦截 `dlopen/dlsym/dlerror/dlclose`，未签名文件转交用户态 loader | 简单 `.so` 可 dlopen，签名文件仍走系统路径 |
| D2 | ELF 映射与重定位（PT_LOAD/RELATIVE/GLOB_DAT/JUMP_SLOT…） | 无外部依赖的 PIE `.so` 可加载并调用函数 |
| D3 | 符号解析（dlsym 宿主动态表）与 DT_NEEDED 依赖（签名库直映，未签名递归） | `.so` 依赖签名库/未签名库混合可用 |
| D4 | TLS、`DT_INIT/INIT_ARRAY` 构造器、析构 | 带构造器/TLS 的库可加载 |
| D5 | Python C 扩展（wheel） | `import` 一个 C 扩展模块成功 |
| D6 | Node `.node` addon（`process.dlopen` 路径） | 简单 N-API 扩展可 require |
| D7 | ABI/版本检查与错误诊断（缺符号、ABI 不匹配） | 错误可定位，不崩溃进程 |
| D8 | 安全门禁：仅 self/lab 构建启用，store 关闭 | `store_build_check` 断言、G4 |
| D9 | G2/G3 证据（模拟器 + 真机） | loader 用例进 nightly/device lab |
| D10 | 文档与回滚（支持边界、已知限制） | framework/README 更新 |

随包签名主程序已通过真机验证，动态库覆盖仍限于签名 overlay。v1 self 构建的工作区原生文件直接执行已通过一次真机 G3 `exec`。运行时共享库加载器尚未实现。 [self 真机复验](../evidence/device-lab/20261127-v1.0.0-mate60-self-g3-exec.json)

## 4. 插件支持策略与稳定性待办

- 0.5.7 已优化[插件清单与侧栏切换](seams/extensions.md#插件清单与侧栏切换)。在普通版测量同一时间打开自动化任务的响应。
- **P1** 插件支持策略文档：支持纯 JS/Cordis、bundle；不支持运行时原生 `.so`/需编译/PTY/桌面能力；
- **P1** 崩溃安全：坏插件导致 Host 退出后，下次启动自动进入安全模式，并提供"禁用最近插件"的恢复路径
  （`BootRecovery` 自动进入安全模式，保留正常启动快照并打开恢复页）；
- **P0/P1** 插件门禁：`nightly-plugin-git-update` 已加入 nightly（本地 PASS）；
  `nightly-recovery` 在模拟器通过恢复页点击回滚，核对配置和原会话。真机装包后复验；
  市场组合插件和发现页已提供回环模型或离线入口。公网依赖图单独验证；
- **P2** 原生插件走构建期 `extensions[]` 签名 overlay（不承诺运行时任意 dlopen）；
- **P2** 安全模型：插件拥有 App 权限，需明示来源/信任与审核策略。

## 5. 待办优先级

| 优先级 | 事项 | 落点 |
| --- | --- | --- |
| P0 | 全量锚点扫描已接入。逐次核对歧义、漂移和跳过数，见[升级排练](upstream-upgrade.md) | `anchors.full.json` + `anchor_scan.py` + bump |
| P0 | pinned PRoot 供应链（源码/构建脚本/版本） | `docs/build-inputs.sha256` + 新 build 脚本 |
| P1 | CI 真跑（PR/nightly/release） | `.github/workflows/*` + self-hosted runner |
| P1 | 真机门禁调度（解锁检测、异步队列） | `device_lab.py` + gate-device |
| P1 | 运行时任意 dlopen（若产品需要） | 新 loader 项目，不属于当前框架 |
| P2 | Liveshare/语音/Office 真机验收 | G2/G3 用例 |
| P2 | JIT 评估（Node 构建变体） | 构建/变体矩阵 |

## 6. 判定规则

- 新能力如果没有 gate、没有证据、没有 manifest/compat 登记：**视为未完成**；
- 能通过上游 seam 解决时，不允许新增运行时 patch；
- 任何"只在模拟器能跑"的东西，必须明确写出真机风险与验证计划。
