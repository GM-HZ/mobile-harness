# 门禁与证据

## 规则

- G0 静态、G1 Host 合同、G2 模拟器、G3 真机、G4 构建与发布。分层与命令改 `scripts/adaptation/registry.py`，先把新增探针加入 Git 索引，再运行该脚本生成 `gates/registry.json`，检查生成差异。
- 命令须可重复执行。用 `requires` 记录环境前提，工具缺环境返回 2。新增门禁在本机单跑并通过注册入口留证，用 `python3 scripts/adaptation/gate_report.py` 确认周报包含该层的条目数与首过、重试通过、失败统计。
- 只对已识别的偶发失败重试，最多 2 次，单独记录 flake。回归用例与隔离期限见 [RSI](../docs/architecture/rsi-loop.md)。验收未运行或跳过的项目不得计作通过。
- 选设备、留证和发行范围见[门禁手册](README.md)。发布须由 `release_gate.py` 核对当前提交与发行范围。
- [版本真机验收](README.md#版本真机验收)按[根规则](../AGENTS.md#真机验收)逐项核对。注册表的 `optional` 只控制默认选取，不能免除版本验收。运行前确认实际选择的项目，结束时逐项核对退出码、探针结果、清理和证据。缺项先补测，分支交付和合并后复测分开记账。
- `device-lab-coding` 为显式选择的真机门禁，会使用手机当前的云端账号。运行范围与清理见[门禁手册](README.md)。
- `device-lab-lsp` 只在显式选择时运行。区分首次下载和缓存复用，真机前提与副作用见[门禁手册](README.md)。
- `device-lab-office` 为显式选择的 self 真机门禁。只用默认云账号，首次转换会下载锁定资源。
- `device-lab-daily` 限空闲的 Mate 60 self 显式执行。设备锁覆盖状态查询和套件执行，防止后台采样时其他门禁拉起应用。
- G2 `extensions-session`、`extensions-market`、`extensions-discover` 共用专用回环模拟器，串行运行。按[手册](README.md)区分模型回环、公开索引和真机证据。
- `installation-meta` 在普通版解包目录上跑。G2 `entry-performance` 在专用回环模拟器完成解包后单独跑，读清单时并发读取自动化任务，保留首次安装和稳态的区别。
- 移动文件合同需同时核对装配类和工具回传字节，见[专项验收](README.md#移动文件)。
- `mobile-images` 在专用回环模拟器的普通包运行，与 AppGallery 共用图片验收，但分别记录变体结果。
- G1 host-regressions 验证 daily 的正文提取，含额外文字、仅推理块或调用工具均不能通过精确复述。
- G1 `guidance-docs` 离线核对[特性清单和逐版记录](../docs/architecture/upstream-upgrade.md)。升级时另用 `upgrade_check.py --base` 核对实际增删，改校验规则后跑 `python3 tests/bench/agent-context.py`。
- 上游升级先暂存子模块指针，清单和 G0 按 Git 索引核验。对候选解包目录单跑 G1 `host-modules`，模块装载与真机启动分别留证。
- G1 `host-regressions` 的 `mobile-stability` 合同覆盖系统返回、短时后台释放与空闲回收。G3 日常场景分报回前台之前的结果和最终结果，不把后者当作后台完成。
- G1 `host-regressions` 验证 ArkWeb 清理时机和转换进程并发、回收、重开。内存验收应报告各阶段进程 PSS，并用进程退出证据区分回收与系统换页。
- G1 的 daily 合同需覆盖系统日志轮转和其他进程的干扰。
- G1 `host-modules` 使用装包版本的连接控制器模拟离线，验证回环初连和单次重连。常驻授权与短时回退由 `host-regressions` 执行。
- G4 对所有候选包逐个核对版本名、构建号和包名。审查实物时传 `--artifacts-dir` 重新计算摘要，历史证据单验不代表实物已复核。G1 覆盖混包和同大小内容变化。
- 本机 G4 和公开分发签名分开记录。拟分发的 self 包还要按[发行构建说明](../docs/architecture/release-runbook.md#local-release-haps)校验同一文件的签名、有效期和设备限制。不得存档签名材料或设备标识。
- Host 回归核对 self 子进程诊断只走标准错误。真机用 glob 和 grep 检查文件名及逐行 JSON，拒绝附加状态行。
- workspace-tools 的 G1 验证命令优先级、离线布局与编译器校验。G2 workspace-tools-session 检查包加载、Git 克隆与默认 Node 测试，Mate 60 独立记录各结果。
- G1 host-contracts 验证本机环境上下文的作用域和清单描述，G2 mobile-files-session 核对模型请求，workspace-tools-session 逐项记录 Python 能力。
- G1 `community-hap` 覆盖未签名包、签名内容一致性、输入白名单及 USB 目标选择。社区归档按[交付手册](../docs/architecture/release-runbook.md#community-self-export)从同提交 G4 实物导出，个人签名副本单独核对并跑 G3。
- G1 `host-regressions` 校验[升级演练](../docs/architecture/upstream-upgrade.md)对 DSH 与独立依赖的版本选择。指定与自动扫描的锚点共用这项规则。
