# 上游 npm 包补丁

## 规则

- 补丁相对 `node_modules`，可用 `-p1` 应用。每份只做一件事，便于回滚。装配时由 `harmonyos_dsh.py` 按序应用一次并核对 marker，缓存键包含补丁哈希。运行时不重复改写。
- 同步 `patches/series.json` 的 marker、removed 和 `patches/TARGETS.md`。被替换的运行时锚点登记到 `adaptation/anchors.json`，同步迁移状态。运行 `python3 scripts/adaptation/patch_targets.py` 生成 `patches/targets.json`。
- 显式跑 `python3 scripts/adaptation/patch_rehearsal.py` 验证锁定的 tarball。实际构建后用 `anchors.py` 核对装配层 marker，跑对应 G2/G3。默认 G1 只检查索引与锚点，不包含补丁排练。
- Bash 在准备隔离环境时失败，保留原错误类型、取消信号和策略。仅向 `workspace-write` 的沙箱不可用错误补充[单次授权说明](../docs/architecture/seams/host-bash-hooks.md)。
- 标有 `onDemandLsp` 的补丁只在 self 按需装配时应用。通用安装图补丁须保留未装完可选层时的回退。两者都参加 G1 排练。
- self 的 TypeScript CLI 在下载校验后、发布前应用签名包提供的单个补丁片段。结果必须与构建机排练后的 SHA-256 匹配。
- 验证启动补丁时，在装配后的 `dsh/` 目录上跑 `node --jitless tests/contract/host-startup.mjs <dsh目录>`，检查设置修订、动态注册及 HTML 清洗。不得延迟身份交换或省略首页校验来缩短计时。
- `office-arkweb.patch` 仅用于 self 按需版，保留上游输入、字体与输出校验。升级同时复核 `office_worker` 的来源摘要和函数边界。
- 历史导入补丁只处理官网普通会话。保留所有者权限、ZIP 限额和显式工作区选择。引导排在 `settings.onboarding` 的 `deepseek-official` 账号步骤之后，跳过标记沿用欢迎说明的持久设置。聊天页和侧栏均不挂入口。验证重启重导时核对会话标识和原事件，见[导入合同](../docs/architecture/seams/history-zip.md)。
- 插件展示索引每次核对实际解析目录。清单的可写性、启停状态和重复 ID 判断不得跨请求缓存。抽屉改动保留即时和减少动态效果分支。见[扩展合同](../docs/architecture/seams/extensions.md#插件清单与侧栏切换)。
- 文件路径、内容引用和草稿遵循[移动文件合同](../docs/architecture/seams/mobile-files.md)。不得用旧回执恢复附件，不得把历史元数据当成本地原件。
- 插件检查超时保留用户自定义值、私有源隔离和取消。拒绝原因按[插件源预检](../docs/architecture/seams/extensions.md#插件源预检)分类。图片处理提示不放宽发送条件。
