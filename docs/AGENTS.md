# 文档维护

## 文档分层

根指令负责通用边界，模块指令只写该范围的特殊约束。[架构索引](architecture/README.md)区分分层与不变量、能力状态、seam 合同和发布手册。兼容决策由 `adaptation/compat.json` 与 `architecture/compat-layer.md` 共同记录。

当前规则保留一处，其他位置链接。计划、历史与决策放 `docs/work/`，平台调研放 `docs/research/`，待办放能力矩阵。历史记录中的版本号、授权与计划不覆盖当前配置。

## 写作规则

以中文为主，命令、路径、锚点与 gate ID 保留原文。正文引用 `docs/evidence/` 中的机器记录，避免粘贴日志或在证据目录写过程说明。文档和证据不得含真实账号、token、cookie 或私钥。

## 文档验证

G1 的 `guidance-docs` 校验指令入口、章节、本地链接和[特性变更记录](architecture/upstream-upgrade.md#3-特性变更记录)，`workflow-check` 校验 CI 接线。修改说明时还要核对命令的参数、前置条件及副作用。
