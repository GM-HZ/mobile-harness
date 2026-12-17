# 打包与装配（含 scripts/build）

## 规则

- 外部输入在 `docs/build-inputs.sha256` 或 lock 固定哈希，构建时校验，禁止隐式下载未锁定内容。日志放 `.build/batch-*/`，失败指明步骤、文件与哈希。
- 顺序为 stage_assets → DSH layer → guest extras → native shell → hvigor。调整顺序同步 `stage-harmonyos.py` 与文档。`harmonyos_dsh.py` 在 `npm ci` 后按[补丁规则](../../../patches/AGENTS.md)应用一次。
- `HARMONY_SELF_BUILD`、`HARMONY_GUEST_LIB_GROUPS`、签名配置和体积预算受 `variants/*.json` 约束。新增开关先定义变体与断言。新增库同步 NOTICE/LICENSE，普通版和 AppGallery 共用锁定的 DSH、dshm 和 Node.js 许可证。
- `docs/guest-tools-lock.json` 的 `installAs` 生成校验清单，CLI 和动态依赖随同组 HAP 签名。更新附加层要验证覆盖安装重新解包。
- 打包行为变化须验证 unsigned Store 与 self 构建，跑 `store_build_check.py`、`variant_check.py`。涉及 AppGallery 时另验原生包。发行范围见[发布手册](../../../docs/architecture/release-runbook.md)。
- 普通包将 Amaro 和 PTC 入口同装进带 SHA-256 身份的独立层。构建目录复用时清掉散件，首次安装和升级验证四个文件均可用。
- DSH 同一作用域内只合并锁定版本、完整性和依赖均一致的 Zod 副本。保留外部 SDK 的根版本，变更锁图时重验两种 Node 解析方式及旧版升级。
- Host 索引基于最终装配布局，不能用于裁剪后的 AppGallery 图。self 按需 LSP 与 Store/lab 随包模式必须分开缓存，核验三个 npm 包及不可移除的 carrier TypeScript。见[交付合同](../../../docs/architecture/seams/host-startup-lsp.md)。
- `HARMONY_OFFICE_DELIVERY` 和 LSP 分别参与分层缓存键。只允许 self 按需获取锁定的两个 Office 资源。引擎升级时复核归档范围、SHA-512、文件长度和 SHA-256，用最终 HAP 验证离线与按需两种布局。
- 按需交付必须同步 Office 构建标记、Kit 补丁与两份 Worker 文件。随包版禁止携带该补丁或安装器。升级时复核 Kit 摘要和提取范围。
- 更新暂存区原生源码和头文件时以内容决定是否复制。内容有变化时使用本次写入时间，避免回切旧源码后 Ninja 复用较新的目标文件。
- 普通版插件展示索引用锁定的 DSH 读取器和最终安装布局生成，仅包含核心包的展示字段。AppGallery 必须排除。更新语言文件、图标路径或分层时跑 `installation-meta` 并与原始读取逐项比较。
- `libdshimage.so` 和 `dsh-native-image.cjs` 属于共享 Host 资源。各变体都要检查两者入包，AppGallery 的原生搜索和限制配置仍须隔离。
- Host Node 从已锁定子模块用 `node24/build.sh` 在隔离目录构建。核验签名、导出和目标依赖后更新输入摘要，保留独立的 Alpine Node。构建索引使用符合 DSH 最低版本的 `HARMONY_BUILD_NODE`，不替换 DevEco 的 Hvigor Node。
- 普通版的 npm 装配层必须保留七个锁定的 Alpine 原生输入，排除 Windows 可执行文件和 glibc 版图像库。调试用未裁剪构建与发布构建分别缓存。
- 普通 HAP 仅在 `--package` 下选择 `HARMONY_HAP_BUILD_MODE=release`。显式指定签名配置，默认仅生成未签名 Release。检查 [G4 实物和签名](../../../docs/architecture/release-runbook.md#local-release-haps)。
- Sharp 和 libvips 原生文件只由包内库提供，DSH ZIP 不得覆盖其挂载位置。首轮云对话使用的 openai 库须随核心层解包。
- self 的工作区 tsc 清单从锁定的完整 TypeScript 生成，交付前检查标准库与损坏缓存。升级 carrier 路径同步 workspace-tools.bash。
- self 的锁定 wheel 共享库在构建期生成 guest-python.inc，保留原始轮子路径和许可。Store 切换清理该命名空间，G4 同时检查 self 编译表与 HAP 实物。
- 锁定 Python 扩展的加载段依赖原始文件布局。不得二次 strip，最终包由 variant_check.py 检查每个加载段的长度及对齐。
- 社区自建复用普通 self 变体。安装助手仅调用本地 SDK，口令由 SDK 交互读取。禁止把个人签名包或凭据放进社区归档，禁止自动卸载重试。见[自建交付手册](../../../docs/architecture/release-runbook.md#community-self-export)。
