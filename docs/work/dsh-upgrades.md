# DSH 升级变更记录

[当前特性清单](../architecture/feature-roadmap.md#1-能力矩阵)定义行为和验收入口。[升级规范](../architecture/upstream-upgrade.md)说明如何追加记录。这里记录产品取舍和实测范围。同一次升级中，同一 ID 只出现一次。成组列出的 ID 共享处置，未覆盖的场景随版本报告保留。

## 0.5.8 · DSH 0.2.2-rc.5

以主线 `ab5c8e8`、build 115 为起点，回溯当时已有的行为和限制并首次编号。[主线证据](../evidence/device-lab/20261212-058-main-recheck.json)只覆盖当次实测。旧版 ZIP 三项来自该提交的 `docs/architecture/seams/history-zip.md`。

| 处置 | ID | 依据与行为 | 核验或缺口 |
| --- | --- | --- | --- |
| 基线 | host startup recovery settings account http sessions context background drawer | 原生 Host、云端对话、窄屏、恢复和前后台。 | 参照 build 115，后台完成与恢复连接分开统计。 |
| 基线 | history zip-guide zip-target zip-reuse | 官网导入器另加账号引导后提示、默认工作区预选和相同归档重导复用。 | 仅旧实现承诺这些移动端附加行为。 |
| 基线 | home attachments images transfer | 用户目录、草稿、图片和系统选择器。 | [附件及图片验证](../evidence/device-lab/20261212-058-115-attachments-plugins.json) |
| 基线 | exec exec-copy guest-tools libraries native-extensions unsigned-libs approval ptc inspector | 普通工作区、签名执行、原生扩展、权限与调试边界。 | 各变体支持程度不同，任意未签名共享库不支持。 |
| 基线 | skill plugins plugin-list mcp lsp office forge liveshare voice remote | 扩展、按需资源、语音与跨设备。 | 覆盖范围以既有合同和当次证据为限。 |
| 基线 | variants appgallery local-inference terminal desktop jit device-lab ci | 发行变体、范围限制及交付流程。 | 本地模型推理已冻结，保留 self。 |

## 0.5.9 · DSH 0.3.0-rc.1

从 `ab5c8e8` 升级。用户确认适配新版、撤下自研 ZIP 逻辑、仅冻结本地模型推理。候选 `8cda1c5`，build 117。探针修正 `0d6a144`。[版本报告](2026-12-13-059-dsh-030.md)和[实测明细](../evidence/device-lab/20261213-059-117-dsh-030.json)记录 G0–G4、失败和复测。

| 处置 | ID | 依据与行为 | 核验或缺口 |
| --- | --- | --- | --- |
| 新增 | node-build | 上游提高运行时下限，补齐鸿蒙 Node 源码构建、平台差异和签名脚本。属于构建适配。 | 新增 G1 `host-modules`，另核对签名输入和设备 Node 版本。 |
| 调整 | host startup http | 原生 Node 24.14.1 → 24.24.0，工作区 Node 不变。重建分层和索引，跟进无 JIT HTTP 入口。 | 装配合同和真机启动通过。空闲 PSS 单次高出 105.7 MiB，需复测。 |
| 调整 | account | 探针读取模型目录改用 `models/catalog`，会话选模及账号边界保留。 | 初次 404，改后七项通过。没有新登录验收。 |
| 上游接管 | history | 由 DSH 负责官网归档导入，保留既有会话。 | 普通包客户端和服务端与上游字节一致。本轮未操作 ZIP，未验证跨版重导。 |
| 移除 | zip-guide zip-target zip-reuse | 按用户决定撤下移动端专属引导、工作区预选、重导复用。移除 `history-zip-client.patch`、`history-zip-preference.patch`、`history-zip-reuse.patch`。 | 同步移除 `history-zip-offline`、`history-zip-onboarding`、`emulator-chat-import`、`emulator-chat-import-ui`。保留旧会话和用户目录。回退需先用隔离副本核对旧版读取能力。 |
| 调整 | voice | 增加 `voice-local-default.patch`，维持 SenseVoice 默认值，尊重显式选择。 | 补丁排练通过，本次未复验录音。 |
| 调整 | ptc liveshare forge | 跟随工具注册和调用接口移动，保留共享授权隔离及随包命令桥。 | Host 合同通过，公网中继、真实私有 PR 未重测。 |
| 调整 | plugins plugin-list drawer home attachments settings | 重定位插件查询、抽屉、路径、输入框和设置补丁。 | G2 发现页配置恢复复测通过，真机关闭设置后从侧栏按系统返回会离开前台。 |
| 调整 | lsp office | 适配版本目录、交付清单和 Kit 入口，保留 self 按需、Store 和 lab 随包。 | self 真机首次安装、跳转与转换通过。随包 LSP 改用 Store 复验，lab 未实测。 |
| 调整 | appgallery | 受限配置同步停用依赖插件和 MCP 管理的上游推荐。 | 本地包结构通过。未做云签名和真机验收。 |
| 保留 | recovery sessions context background | 保留原会话、恢复与前后台合同。 | 320 条升级前时间的会话、87 个工作区目录，未逐 ID 比对。30 秒样本返回后才写入。长对话专项未跑。 |
| 保留 | images transfer exec exec-copy guest-tools libraries native-extensions approval inspector | 保留图片、系统文件、签名工具、审批和调试边界。 | 普通包图片、Inspector 和真机执行、扩展、编程通过。未覆盖全部系统文件来源。 |
| 保留 | skill mcp remote variants device-lab ci | 扩展与交付边界不变，远程主机仍属实验。 | 回环扩展和本地交付检查通过，远程主机真机、CI runner 未验。 |
| 冻结 | local-inference | 延续用户指定的本地推理冻结。self 和语音识别继续维护。 | 未调用本地模型，未跑包含该路径的组合套件。 |
| 保留 | unsigned-libs terminal desktop jit | 延续不支持、延期和无 JIT 边界。 | 无新增支持承诺。 |

## 0.5.10 · DSH 0.3.0-rc.1

沿用 build 117 的 DSH 和 Node 锁定输入。仅调整三项既有行为，见[日常使用合同](../architecture/seams/host-startup-lsp.md#普通包的日常使用)。

| 处置 | ID | 依据与行为 | 核验或缺口 |
| --- | --- | --- | --- |
| 调整 | host | 空闲期按堆增长回收启动及大任务临时对象。 | 同机同阶段采集应用总 PSS，独立列出 Host 及启动延迟。 |
| 调整 | background | 未开启常驻时，为进行中的轮次申请有界短时任务。 | 断开转发后切桌面 30 秒，分报后台完成、回前台续跑和重启。 |
| 调整 | drawer | 系统返回逐层关闭面板并保留对话。 | G1 回调合同和真机按键。 |
| 保留 | node-build startup recovery settings account http sessions context history home attachments images transfer | 沿用启动、账号、导入与文件合同。 | G1、G2、真机日常任务，专项边界沿用上一版。 |
| 保留 | exec exec-copy guest-tools libraries native-extensions unsigned-libs approval ptc inspector skill plugins plugin-list mcp lsp office forge liveshare voice remote | 保留工作区、授权、扩展和按需资源边界。 | G2、G3 按既有套件验收，未覆盖项单列。 |
| 保留 | variants appgallery terminal desktop jit device-lab ci | 变体与交付边界不变。 | 本地构建演练，未做商店上传。 |
| 冻结 | local-inference | 延续本地推理冻结。 | 不运行包含该路径的组合套件。 |

## 0.5.11 · DSH 0.3.0-rc.1

保留既有锁定输入。仅在普通包调整[后台缓存与空闲进程](../architecture/seams/host-startup-lsp.md#普通包的内存回收)。

| 处置 | ID | 依据与行为 | 核验或缺口 |
| --- | --- | --- | --- |
| 调整 | background | build 120 持续后台 5 秒后请求 ArkWeb 完整缓存回收，快速切回取消，保持短时与常驻权限不变。 | 核对缓存请求、分进程 PSS、后台写入与恢复。 |
| 调整 | office | 已完成的转换不应长期占用进程。空闲释放，后续请求共享重连。 | G1 并发及释放、G3 实际 PDF 和子进程退出。 |
| 保留 | host node-build startup recovery settings account http sessions context history drawer home attachments images transfer | 保持运行时、账号、导入与文件兼容。 | G1、G2、G3，未涉及的 UI 专项沿用上版。 |
| 保留 | exec exec-copy guest-tools libraries native-extensions unsigned-libs approval ptc inspector skill plugins plugin-list mcp lsp forge liveshare voice remote | 保留命令、插件、授权与隔离。 | G2、G3 按既有套件验收。 |
| 保留 | variants appgallery terminal desktop jit device-lab ci | 保留发行范围与无 JIT 边界。 | 本地 G4，不上传。 |
| 冻结 | local-inference | 继续冻结。 | 不运行包含本地推理的组合套件。 |

## 0.5.12 · DSH 0.3.0-rc.1

| 处置 | ID | 依据与行为 | 核验或缺口 |
| --- | --- | --- | --- |
| 调整 | background recovery settings | 按系统状态保护活跃轮次，恢复常驻偏好并尊重停止，断网保留回环重连。 | [合同](../architecture/seams/host-startup-lsp.md)、G1 生命周期与实际连接模块、G3 daily。 |
| 保留 | host node-build startup account http sessions context history drawer home attachments images transfer | 不改鉴权、数据位置或编辑行为。 | G1 和 G2，G3 云端任务及重启续聊。 |
| 保留 | exec exec-copy guest-tools libraries native-extensions unsigned-libs approval ptc inspector skill plugins plugin-list mcp lsp office forge liveshare voice remote | 工具与权限不变。 | G2、G3。 |
| 保留 | variants appgallery terminal desktop jit device-lab ci | 保留发行差异和上游锁定。 | G4 本地演练。 |
| 冻结 | local-inference | 不启用。 | 不执行包含推理的组合套件。 |

## 0.5.13 · DSH 0.3.0-rc.1

| 处置 | ID | 依据与行为 | 核验或缺口 |
| --- | --- | --- | --- |
| 调整 | recovery settings | 纠正通用设置的客户端按钮引用，恢复原有三个移动入口。 | G1 host-modules 和真机点按。 |
| 调整 | variants ci | 联合演练逐包核对版本、构建号和包名，按签收目录复算摘要。 | G1 版本混用、G4 [候选包复核](../architecture/release-runbook.md)。 |
| 保留 | host node-build startup account http sessions context history drawer home attachments images transfer background | 冻结运行时，核对全新安装及保留数据升级。 | G1、G2 与 Mate 60 G3。 |
| 保留 | exec exec-copy guest-tools libraries native-extensions unsigned-libs approval ptc inspector skill plugins plugin-list mcp lsp office forge liveshare voice remote | 不改变运行时权限。 | G2、G3。 |
| 保留 | appgallery terminal desktop jit device-lab | 保留独立包名、设备与运行范围。 | 本地 G4。 |
| 冻结 | local-inference | 保持冻结。 | 不运行含本地推理的组合套件。 |

## 0.5.14 · DSH 0.3.0-rc.1

从 build 122 的首次安装失败复现，阻断候选的三处原因纳入门禁。无能力删减和新增。

| 处置 | ID | 依据与行为 | 核验或缺口 |
| --- | --- | --- | --- |
| 调整 | variants ci | 按变体隔离 Release HAP 路径，正式签名前复核 SDK 和签名类型。 | G1、G4，当前仅本地调试签名。 |
| 调整 | startup images libraries | 避免解压覆盖图片库的绑定位置，首轮云对话依赖进入核心层。 | G2 首次安装、G3、G4。 |
| 调整 | inspector | 首次配置可能没有 pnpm 锁文件，快照和恢复须能保留原来的缺失状态。 | G2 Inspector 和原生探针。 |
| 保留 | recovery settings host node-build account http sessions context history drawer home attachments transfer background | 延续设置各入口和日常体验。 | G1、G3。 |
| 保留 | exec exec-copy guest-tools native-extensions unsigned-libs approval ptc skill plugins plugin-list mcp lsp office forge liveshare voice remote | 不改变运行时权限。 | G2、G3。 |
| 保留 | appgallery terminal desktop jit device-lab | 保留独立包名、设备与运行范围。 | 本地 G4。 |
| 冻结 | local-inference | 继续冻结。 | 不构建或测试本地推理。 |

## 0.5.15 · DSH 0.3.0-rc.1

维持上游版本。新增 `mobile-mcp-stdio.patch` 复用进程，`mobile-mcp-budget.patch` 让本地默认探测遵循启动设置，整次最多 30 秒，列工具最多 10 秒。

| 处置 | ID | 依据与行为 | 核验或缺口 |
| --- | --- | --- | --- |
| 调整 | mcp | 复用响应协议发现的 stdio 进程，保留旧服务提前退出后的初始化。 | G1、G2、Mate 60 首连与重启。 |
| 保留 | variants ci startup images libraries inspector | 继续按原有门禁验证首次安装、变体和发行包。 | G1、G2、G4。正式签名待补。 |
| 保留 | recovery settings host node-build account http sessions context history drawer home attachments transfer background | 延续设置各入口和日常体验。 | G1、G3。 |
| 保留 | exec exec-copy guest-tools native-extensions unsigned-libs approval ptc skill plugins plugin-list lsp office forge liveshare voice remote | 不改变运行时权限。 | G2、G3。 |
| 保留 | appgallery terminal desktop jit device-lab | 保留独立包名、设备与运行范围。 | 本地 G4。 |
| 冻结 | local-inference | 继续冻结。 | 不构建或测试本地推理。 |

## 0.5.16 · DSH 0.3.0-rc.1

根据 Mate 60 上的用户项目复现通过 `mobile-directory-picker.patch` 纠正目录选择，并修复网页抓取。保留旧项目和账号目录。build 126 在真机发现标准输出混入退出诊断，build 127 将其移至标准错误，保留原退出码。

| 处置 | ID | 依据与行为 | 核验或缺口 |
| --- | --- | --- | --- |
| 调整 | home http exec | 选择器与执行目录对齐，保留单次审批。无 WASM 时先初始化随包请求调度器。 | G1 mobile-files、host-modules，G2 mobile-files-session、extensions-session，G3 真实新建项目和抓取。 |
| 保留 | mcp variants ci startup images libraries inspector recovery settings host node-build account sessions context | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 保留 | history drawer attachments transfer background exec-copy guest-tools native-extensions unsigned-libs approval ptc skill plugins plugin-list | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 保留 | lsp office forge liveshare voice remote appgallery terminal desktop jit device-lab | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 冻结 | local-inference | 本地推理继续冻结。 | 未构建或测试。 |

## 0.5.17 · DSH 0.3.0-rc.1

按真实项目检查工具可用性，保留受管命令的权限边界和 Node 默认测试隔离。

| 处置 | ID | 依据与行为 | 核验或缺口 |
| --- | --- | --- | --- |
| 调整 | exec guest-tools lsp | 复用已有 Git、pnpm 和完整 TypeScript。工作区启动脚本不用于流式协议。 | G1 `workspace-tools`，G2 `workspace-tools-session`（`emulator-workspace-tools`），真机单列默认测试、子进程、TS2322 与离线包实际导入。 |
| 保留 | home http mcp variants ci startup images libraries inspector recovery settings host node-build account | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 保留 | sessions context history drawer attachments transfer background exec-copy native-extensions unsigned-libs approval ptc skill plugins | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 保留 | plugin-list office forge liveshare voice remote appgallery terminal desktop jit device-lab | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 冻结 | local-inference | 本地推理继续冻结。 | 未构建或测试。 |

## 0.5.18 · DSH 0.3.0-rc.1

注入当前会话适用的鸿蒙环境说明，明确已安装、已验证、条件性和未知能力。保留上游字段、权限和目录校验。

| 处置 | ID | 依据与行为 | 核验或缺口 |
| --- | --- | --- | --- |
| 调整 | context guest-tools host | 普通本机 Agent 使用 DSH 公共上下文接口。依赖描述修正，保留原有版本及路径。 | G1 host-contracts，G2 mobile-files-session、workspace-tools-session，真机云端问答及表格、图片、XML 操作实测。 |
| 保留 | exec lsp home http mcp variants ci startup images libraries inspector recovery settings node-build | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 保留 | account sessions history drawer attachments transfer background exec-copy native-extensions unsigned-libs approval ptc skill plugins | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 保留 | plugin-list office forge liveshare voice remote appgallery terminal desktop jit device-lab | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 冻结 | local-inference | 本地推理继续冻结。 | 未构建或测试。 |

## 0.5.19 · DSH 0.3.0-rc.1

统一项目选择、注册、命令执行目录和旧会话工作目录。

| 处置 | ID | 依据与行为 | 核验或缺口 |
| --- | --- | --- | --- |
| 调整 | home exec mcp context approval sessions | 选择器与注册共用受管目录检查。新增 `mobile-workspace-registration.patch`、`mobile-workspace-create-rpc.patch`。旧会话由用户预览并确认复制，全局配置不搬迁，单次审批保留。 | G1 `mobile-files`、`host-contracts`、`patch-rehearsal`，G2 `mobile-files-session`、`extensions-session`，三版整合验收。 |
| 保留 | guest-tools host lsp http variants ci startup images libraries inspector recovery settings node-build account | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 保留 | history drawer attachments transfer background exec-copy native-extensions unsigned-libs ptc skill plugins plugin-list office forge | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 保留 | liveshare voice remote appgallery terminal desktop jit device-lab | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 冻结 | local-inference | 本地推理继续冻结。 | 未构建或测试。 |

## 0.5.20 · DSH 0.3.0-rc.1

保留受管 Node 可验证的内存统计，拆开进程、管道和隔离测试。

| 处置 | ID | 依据与行为 | 核验或缺口 |
| --- | --- | --- | --- |
| 调整 | guest-tools exec | 仅在 RSS 无权读取或缺失时返回可测量的 V8 字节数。保留标准启动行为和真实失败，未改变隔离、签名和权限。 | G1 `compat-contracts`，G2 `workspace-tools-session`，Mate 60 整合候选专项。 |
| 保留 | home mcp context approval sessions host lsp http variants ci startup images libraries inspector | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 保留 | recovery settings node-build account history drawer attachments transfer background exec-copy native-extensions unsigned-libs ptc skill | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 保留 | plugins plugin-list office forge liveshare voice remote appgallery terminal desktop jit device-lab | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 冻结 | local-inference | 本地推理继续冻结。 | 未构建或测试。 |

## 0.5.21 · DSH 0.3.0-rc.1

复用随包签名库机制恢复锁定 Python 依赖，保持 Store、self 和 AppGallery 隔离。

| 处置 | ID | 依据与行为 | 核验或缺口 |
| --- | --- | --- | --- |
| 调整 | guest-tools variants exec libraries startup | 启动核对散件完整内容，防止旧 .pth 指向未绑定的库。受管 Node 标准流改用单向管道，同步 Worker 入口与预加载模块分离，默认测试继续启用进程隔离。self 原生 wheel 绑定按锁生成，排除二次 strip，核验加载段对齐，保留文件布局和许可，Store 清理生成库。按真实读写和计算任务验收。 | G1 `workspace-tools`，G2 `workspace-tools-session`，G3 七项与 Mate 60 项目，G4 变体和签名库清单。 |
| 调整 | home context | 删除旧项目迁移命令和注册，普通本机切换目录按 DSH 文件系统解析后校验受管根。 | G1 `mobile-files`、`host-contracts`，G2 `mobile-files-session`。 |
| 调整 | lsp | 内置按需 TypeScript 服务通过 stdio 环境标记和 CLI 路径联合选择，省略无关的 Python 扩展绑定。 | G1 `host-regressions`，G3 `device-lab-lsp` 按原时限检查两种语言的定义跳转。 |
| 保留 | mcp approval sessions host http ci images inspector recovery settings | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 保留 | node-build account history drawer attachments transfer background exec-copy native-extensions unsigned-libs ptc skill plugins plugin-list | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 保留 | office forge liveshare voice remote appgallery terminal desktop jit device-lab | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 冻结 | local-inference | 本地推理继续冻结。 | 未构建或测试。 |

## 0.5.22 · DSH 0.3.0-rc.1

修复普通包社区市场已安装但无法发现包管理器或获取目录的问题。

| 处置 | ID | 依据与行为 | 核验或缺口 |
| --- | --- | --- | --- |
| 调整 | plugins http | [社区市场](../architecture/seams/extensions.md#社区市场)复用受管插件管理服务及随包客户端。输出失败等待进程退出。 | G1 `compat-contracts`、`host-contracts`，G2 `extensions-market`，真机社区目录及云对话另验。 |
| 保留 | guest-tools variants exec libraries startup home context lsp | 维持原有配置和受管工作区边界。 | 按能力矩阵核对。 |
| 保留 | mcp approval sessions host ci images inspector recovery settings | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 保留 | node-build account history drawer attachments transfer background exec-copy native-extensions unsigned-libs ptc skill plugin-list | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 保留 | office forge liveshare voice remote appgallery terminal desktop jit device-lab | 沿用现有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 冻结 | local-inference | 本地推理继续冻结。 | 未构建或测试。 |

## 0.6.0 · DSH 0.3.0-rc.1

按社区个人调试场景整理已有 self 交付，不增加应用权限。Host Node 固定 24.24.0，重建同一源码以移除本机构建路径。

| 处置 | ID | 依据与行为 | 核验或缺口 |
| --- | --- | --- | --- |
| 新增 | community | [个人签名安装](../community-install.md)和按锁定清单导出的构建输入。 | G1 `community-hap`，G4 实物和个人签名副本比对。真机首次安装和保留数据升级分别验收。 |
| 调整 | ci variants node-build | 独立导出未签名 self。保留原有发布签名检查和版本身份。 | 本地演练与工作流静态检查。未触发远端发布。 |
| 保留 | plugins http guest-tools exec libraries startup home context lsp | 保留 0.5.22 市场修复和受管工具。 | 真机社区市场和 G3 待测。 |
| 保留 | mcp approval sessions host images inspector recovery settings | 沿用原有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 保留 | account history drawer attachments transfer background exec-copy native-extensions unsigned-libs ptc skill plugin-list | 沿用原有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 保留 | office forge liveshare voice remote appgallery terminal desktop jit device-lab | 沿用原有变体边界及权限。 | 按能力矩阵复验受影响路径。 |
| 冻结 | local-inference | 本地推理继续冻结。 | 不运行此路径。 |
