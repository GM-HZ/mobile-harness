# Mobile Harness · HarmonyOS 适配

`main` 处于第一可用版本的功能冻结期。只做修复、稳定性、体验、性能、文档和发布维护。新增能力须先在 [阶段计划](docs/work/2026-11-21-first-usable-version.md) 说明理由，明确“解锁功能”并获确认。

## 按任务读取

- 修改前遵循目标目录沿途的 `AGENTS.md`，已加载的无需重读。改 `scripts/build/` 也看[打包规则](runtime/harmonyos/packaging/AGENTS.md)，改门禁脚本也看[门禁规则](gates/AGENTS.md)。
- 判断能力状态或支持范围看[能力矩阵](docs/architecture/feature-roadmap.md)。选择适配层、改上游接触点或升级 DSH 看[框架](docs/architecture/framework.md)对应章节。落点不明先在 `docs/work/` 写方案。
- 上游 npm 与子模块源码只读。优先扩展点，其次[包级补丁](patches/AGENTS.md)，最后才用[运行时补丁](packages/dsh-host/AGENTS.md)，须有锚点、G1 合同和迁移目标。升级须更新 `versions.lock.json`、排练 bump 并通过 G0–G4。
- 构建与发布遵循[变体和发布手册](docs/architecture/release-runbook.md)。Store 禁含 self/lab 的 `mh-exec`、shim 和 overlay 库。AppGallery 用独立包名与原生运行时。改 `HARMONY_SELF_BUILD` 同跑 `store_build_check.py` 和 `variant_check.py`。

## 权限与完成定义

- 夹具仅限专用回环模拟器。真实凭据不入库、不进日志和证据，真机临时凭据用后清理。保护已有数据和他人改动。覆盖安装、清数据、推送、合并和发布按用户授权范围执行。
- 在独立分支验证。行为变化须有注册门禁，同一提交同步受影响的模块规则、合同、补丁目标及能力状态。所有 overlay、原生绑定、输入 pin、变体开关和补丁都要纳入 `adaptation/manifest.json`。新增文件先加入 Git 索引，清单范围内有变化时运行 `python3 scripts/adaptation/inventory.py`。
- 每组改动交付前运行 `python3 gates/run.py --tier G0,G1 --record --fail-on-skip`，按模块补[专项验证和证据](gates/README.md)。报告失败、跳过及缺少的环境。纯文档改动无需为补环境启动设备或打包。确认差异仅含本任务内容，说明提交和推送状态。合并前跑 G2，合并后在 `main` 重跑 G0–G3 并留证。
