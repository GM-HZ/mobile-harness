# Mobile Harness · HarmonyOS 适配

`main` 处于第一可用版本的功能冻结期。只做修复、稳定性、体验、性能、文档和发布维护。新增能力须先在 [阶段计划](docs/work/2026-11-21-first-usable-version.md) 说明理由，明确“解锁功能”并获确认。

## 按任务读取

- 修改前遵循目标目录沿途的 `AGENTS.md`，已加载的无需重读。改 `scripts/build/` 也看[打包规则](runtime/harmonyos/packaging/AGENTS.md)，改门禁脚本也看[门禁规则](gates/AGENTS.md)。
- 判断能力状态或支持范围看[能力矩阵](docs/architecture/feature-roadmap.md)。选择适配层、改上游接触点或升级 DSH 看[框架](docs/architecture/framework.md)对应章节。落点不明先在 `docs/work/` 写方案。
- 上游 npm 与子模块源码只读。优先扩展点，其次[包级补丁](patches/AGENTS.md)，最后才用[运行时补丁](packages/dsh-host/AGENTS.md)，须有锚点、G1 合同和迁移目标。升级 DSH 或 Host Node、增减适配或交还上游时，按[升级规范](docs/architecture/upstream-upgrade.md)对照特性、记录变更，升级须更新 `versions.lock.json`、排练 bump 并通过 G0–G4。
- 构建与发布遵循[变体和发布手册](docs/architecture/release-runbook.md)。Store 禁含 self/lab 的 `mh-exec`、shim 和 overlay 库。AppGallery 用独立包名与原生运行时。改 `HARMONY_SELF_BUILD` 同跑 `store_build_check.py` 和 `variant_check.py`。

## 权限与完成定义

- 夹具仅限专用回环模拟器。真实凭据不入库、不进日志和证据，真机临时凭据用后清理。保护已有数据和他人改动。覆盖安装、清数据、推送、合并和发布按用户授权范围执行。
- 在独立分支验证。行为变化须有注册门禁，同一提交同步受影响的模块规则、合同、补丁目标及能力状态。所有 overlay、原生绑定、输入 pin、变体开关和补丁都要纳入 `adaptation/manifest.json`。新增文件先加入 Git 索引，清单范围内有变化时运行 `python3 scripts/adaptation/inventory.py`。
- 每组改动交付前运行 `python3 gates/run.py --tier G0,G1 --record --fail-on-skip`，按模块补[专项验证和证据](gates/README.md)。核对差异只含本任务，保留原有未跟踪文件。用同一候选包验收，记录源码提交、版本号、构建号、变体和包摘要。只补文档或证据且产物未变时，可引用本轮同一候选包的实测记录。

## 真机验收

- **除非用户明确说本次不用真机，每轮交付都必须在真机验证。** 当前主验设备为 Mate 60，使用签名 self 包，保留账号、引导、会话和工作区。仅在用户未操作手机、设备已解锁、无进行中的会话或未保存编辑时开始。提前说明切后台、重启、云端调用等影响。用户开始使用手机时暂停后续操作。
- self 候选版逐项跑完 [G3 七项](gates/README.md#版本真机验收)，包括 `verify`、`exec`、`overlay`、`coding`、`daily`、`lsp`、`office`。另在真机复现并验收本轮改动的实际使用路径。界面改动要实际点按，性能改动要报告同口径前后实测。启动成功、接口计时、模拟器或桌面浏览器结果均不能代替完整真机验收。
- 锁屏、占用、离线、缺账号或环境时记录阻塞，条件恢复后继续。未跑、跳过、失败或缺证据的项目不得算通过。用户明确免测时记录范围。未经免测且缺项时停在分支，标明「验收未完成」。

## 版本交付与合并

1. 在当前目录用独立版本分支开发，新分支名用 `codex/harmonyos-<完整版本号>-<主题>`，例如 `codex/harmonyos-0.5.7-performance`。先提交实现及对应测试、规则和合同，保留主分支基线。
2. 在版本分支完成 G0、G1、相关 G2、真机 G3 和版本构建 G4，按[门禁手册](gates/README.md)留证。验收记录另提交。按授权推送版本分支，核实远端状态。提交、推送、合并和发布分别确认范围。
3. 在对话中交付完整报告，写明解决的问题、实现与边界、前后数据、各门禁结果、失败与重试、未覆盖项、数据保留、遗留风险、分支和提交号、推送与合并状态。附签名 HAP 和脱敏验收报告链接，说明当前需要用户验收的内容。
4. **交付后停在版本分支，等用户看过报告后明确指示合并。** 门禁通过、提交或推送分支、用户说“没问题了再合并”均不构成即时合并授权。未经明确指令，不移动本地或远程 `main`，不打标签、不发布。
5. 获得合并指令后核对分支、候选提交和验收范围。合并前确认 G2 已通过，合并后在 `main` 重跑 G0–G3 并单独留证，报告结果和推送状态。
