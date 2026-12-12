# 能力矩阵与新增功能的落点

> **当前阶段：功能锁定（feature freeze），目标"第一可用版本"。**
> 本文件保留为能力现状与未来扩展的参考；冻结期间不新增能力，只修 bug/稳定性/体验/性能。
> 解锁新功能必须先更新 `docs/work/` 的阶段说明并经确认。

本文件描述**当前能力状态**与"新功能该加在哪里"。状态随实现变化时在同一提交更新。

## 1. 能力矩阵

| 能力 | 状态 | 说明 / 证据 |
| --- | --- | --- |
| 包内签名 ELF 与工作区脚本 | ✅ | Mate 60 已验证随包 Node 运行工作区 JS、Python 原生库和签名 jq。 [真机记录](../evidence/device-lab/20261126-mate60-1.0.0-g3-recheck.json) |
| 工作区原生文件直接执行（`./tool`） | 🔶 | self 对逐字节相同的核心命令副本复用包内签名原件，保留调用名和参数。Mate 60 已验证改名后的 Node 和 BusyBox，其他原生文件需单独验收。[主线对照与 G3 复验](../evidence/device-lab/20261212-main-self-build80-mate60-g3.json) · [历史复验](../evidence/device-lab/20261127-v1.0.0-mate60-self-g3-exec.json) |
| 运行时下载静态/动态工具 | 🔶 | 已验证固定版本 jq 的包校验和随包签名执行路径。其他下载的原生工具仍须按各自路径验收。 |
| 工作区限定执行（`workspace-write`） | 🔶 | Mate 60 应用内 Landlock 查询返回 `ENOSYS`，该模式仍缺可用的强制沙箱后端。文件工具可以在工作区内编辑。Bash 准备失败时保留拒绝结果并提示按命令申请单次授权。 [真机记录](../evidence/device-lab/20261126-mate60-1.0.0-g3-recheck.json) |
| 常用动态库覆盖 | ✅ | `patches/`? 不，`docs/guest-tools-lock.json` libraries + `HARMONY_GUEST_LIB_GROUPS` |
| 构建期签名原生扩展（dlopen） | ✅ | `extensions[]` overlay；node 扩展 dlopen 实测 |
| 运行时任意未签名 `.so` dlopen | ❌ | 只有构建期签名；需用户态 dlopen 加载器（大工程） |
| Forge（真实账号/GitHub） | ✅ | 真实私有 PR 验收；launcher 走 packaged spawn |
| LiveShare（relay/浏览器） | 🔶 | 本地/中继 fixture 通过；真机与公网 Relay 未验 |
| LSP（代码智能） | 🔶 | 默认关闭。PluginManager 启用，self 首次启用下载锁定的 JS 语言服务，Store / lab 在可选层离线提供。见 [交付合同](seams/host-startup-lsp.md) |
| 手机文件与目录 | 🔶 | [桌面路径、附件草稿与系统选择器](seams/mobile-files.md)。普通版与 AppGallery 共用原生图片处理。系统分享与相册格式需按设备验证。 |
| DeepSeek 官网历史 | 🔶 | [v3 ZIP 导入](seams/history-zip.md)优先默认工作区，精确重导复用会话。授权 API 自动同步待接入。 |
| 语音输入（SenseVoice） | 🔶 | 设备路径适配中；`emulator-voice-input` |
| Office 预览/转换 | 🔶 | self 按需获取转换资源，Store/lab 随包。Mate 60 self 按需版已通过 ArkWeb 的 DOCX → PDF 真机验证，其他格式和随包版仍需分别验收。见[交付合同](seams/host-startup-lsp.md#office)、`device-lab-office` 和 `emulator-office*` |
| Skill | 🔶 | 内置、项目和插件提供的技能。项目优先级、热更新和隔离见 `extensions-session`。 |
| 包管理（pnpm/插件） | 🔶 | 官方市场、纯 JS 依赖、升级回滚、卸载和恢复。见 `extensions-market`、`extensions-discover` 和 `emulator-plugin-*`。 |
| MCP | 🔶 | Node、Python 3、已安装包的 npx 兼容入口和 Streamable HTTP。无通用 npx 下载或 uvx。见[扩展合同](seams/extensions.md)。 |
| PTY / 终端 | ⏸ 延期 | 平台无 `/dev/ptmx`；不作为当前目标 |
| GUI/手机操控、容器/systemd/dbus | ⏸ 范围外 | 平台边界 |
| Node JIT | ⏸ 当前 jitless | 构建默认 `--jitless`；可另评估 |
| 远程主机 | 🔶 | self/lab 提供 HTTPS 直连实验入口。SSH 隧道、断线续接和真机待验 |
| AppGallery 发布变体 | 🔶 | 独立包名与隐私入口、原生图片处理和搜索。发布演练校验原生包形状 |
| 后台常驻（HarmonyOS 长时任务） | ✅ | 默认关闭，开启后申请通知权限；真机后台 35 分钟/锁屏通过；通知停止 action 待点击验证 |
| 真机自动化门禁 | 🔶 | device_lab 协议就绪；需解锁/在线，脚本化调度待接 CI |
| CI runner 实跑 | 🔶 | 4 个 workflow 已定义；本地等价验证完成，未在 runner 实跑 |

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
| P0 | ~~全量锚点扫描（host patch 全覆盖）~~ 已完成：44 literal 全映射/校验，15 ambiguous 仅存在性 | `anchors.full.json` + `anchor_scan.py` + bump |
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
