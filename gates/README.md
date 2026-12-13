# 门禁选择与留证

`python3 gates/run.py --list` 列出各层命令。改注册项见[门禁规则](AGENTS.md)。常规交付命令在[根指令](../AGENTS.md)。G0 校验适配清单、pin 与子模块，G1 校验 Host、锚点、兼容层、指令与 CI 接线。

## 专项验证

默认不选 optional 项。G1 的 `upstream-anchors` 依赖本地 DSH 装配层，缺少时会跳过。需要时用 `--only` 明确列出。例如改 Host 运行时补丁，准备好对应装配层后执行

```sh
python3 gates/run.py --tier G1 --only host-contracts --record --fail-on-skip
```

G2 的 `nightly-recovery` 在专用回环模拟器注入崩溃夹具。先选好 `MH_EMULATOR` 并确认测试数据可恢复。完整能力回归还会重置账号数据，需要另一台专用模拟器。具体前提见 [nightly 工作流](../.github/workflows/gate-nightly.yml)。

```sh
python3 gates/run.py --tier G2 --only nightly-recovery --record --fail-on-skip
```

G3 只接受已连接且解锁的 USB 真机。多台时将 `MH_DEVICE` 设为 HDC 中目标的连接键。先核对目标和安装变体，再按授权运行。以下命令等待解锁最多 120 秒。

```sh
python3 scripts/adaptation/device_lab.py --target "${MH_DEVICE:?}" run --suite verify --wait-unlock 120
```

`exec`、`overlay` 需要真实模型调用，分别替换 `verify` 运行。三项均要求探针退出 0 且写出 `ok:true`。套件证据在 `docs/evidence/device-lab/`，Forge 专项在 `docs/evidence/forge/`。签名变体判定与 G4 的 Store、self、AppGallery 验收见[发布手册](../docs/architecture/release-runbook.md)。只有 `v0.5.0` 预览标签在 CI 使用 `--store-only`。

## 结果判读

- `gates/run.py` 把含未填占位符的命令、工具退出码 2 记为 SKIP。用 `--fail-on-skip` 让所选项的跳过导致失败。直接运行设备脚本时另看锁占用和锁屏状态。
- 默认结果在 `docs/evidence/gates/<层或层组合>/<commit>.json`，含退出码、用时和输出尾部。相同提交与层组合重跑会覆盖文件，分批验证用不同的 `--evidence-dir`。CI 单独上传产物。
- `--record` 追加 `docs/evidence/rsi/ledger.jsonl`。核对记录与证据的提交和结果。周报按层聚合，单项以 JSON 为准。发布记录在 `docs/evidence/release/`。

## 版本真机验收

遵循[根目录的验收与合并规则](../AGENTS.md#真机验收)。self 候选版在同一签名包上完成下表七项，再验证本次改动的真机场景。开始前核对版本、构建号、变体、设备和云端账号。每项开始前确认手机仍可用，串行执行，用户在操作时等候。带 `<target>` 等占位符的条目会被跳过，直接跑整层或只跑 `verify` 都不能证明七项通过。

| 项目 | 必须核对的结果 |
| --- | --- |
| `verify` | 普通模式、启动状态、认证请求与检查结束后的 Host 健康 |
| `exec` | 默认模型的 Bash 调用、命令标记、输出和逐项退出码 |
| `overlay` | 签名原生扩展、动态库和实际命令输出 |
| `coding` | 文件修改、Diff、重连、拒绝、单次审批与撤销 |
| `daily` | 前后台切换、上下文、重启后恢复与临时工程清理 |
| `lsp` | TypeScript 和 Python 定义跳转、重启复用与启用状态恢复 |
| `office` | 真实 Skill、DOCX 转 PDF、结果和临时资源清理 |

前三项用设备实验室直接运行。连接多台 USB 真机时，按上文在 `run` 前传入 `--target`。后四项用下文的注册入口逐项运行，命令自动选设备，须只有一台 USB 真机连接。将多次验收的证据存到不同目录，保留失败及重试结果。检查机器记录中的 `passed`、`probeOk` 和 `ok`，脱敏后再提交。报告区分首次安装与缓存复用、后台已完成与返回后完成、接口耗时与屏幕实测。

```sh
python3 scripts/adaptation/device_lab.py run --suite verify
python3 scripts/adaptation/device_lab.py run --suite exec
python3 scripts/adaptation/device_lab.py run --suite overlay
```

## G3 默认权限编程回归

在已解锁的 USB 手机上使用已有的 DeepSeek Flash 云端账号。需要装配缓存中的 `ws`，
每轮会发起六次模型对话。请在手机空闲时单独运行。

```sh
python3 gates/run.py --tier G3 --only device-lab-coding --record --fail-on-skip
```

探针在专属工作区修复分页函数，短暂切到桌面并断开本次 HDC 转发，返回后核对会话、
文件内容和客户端 Diff。默认执行、明确拒绝、单次允许、再次默认执行四次尝试中，
仅允许已核实参数及项目内容的 Node 测试执行一次。最后用文件编辑工具还原代码并检查反向 Diff。
它通过审批协议回应请求，不模拟点击，也不切换会话权限。结束时归档会话，删除本轮工作区和临时目录。
与原有 `exec`、`overlay` 分开记分。证据见 `docs/evidence/device-lab/coding.json`。

## G3 self 代码导航

G2 的 `nightly-lsp-bundle` 使用已安装普通 Store 包的专用回环模拟器。它会核对可选层内的 TypeScript 和 Pyright 文件。self 包按需下载这两项，使用下方真机流程验证。

在已解锁、无运行中会话的 Mate 60 self 上执行 `python3 gates/run.py --tier G3 --only device-lab-lsp --record --fail-on-skip`。使用手机当前云账号和实际网络，首次启用需访问 npm。探针会重启应用、切换内置 LSP，结束时恢复原启用状态，保留下载缓存。证据的 `initialCache` 区分首次安装和已有安装，后者不能作为首次下载证据。

### Mate 60 Office

`python3 gates/run.py --tier G3 --only device-lab-office --record --fail-on-skip` 在解锁的 Mate 60 self 按需版上运行。应用在前台且无运行中的会话，使用默认 DeepSeek 云账号调用 Office 技能和转换工具。首次使用需要访问 npm，约 46 MiB。探针仅删除自己建立的夹具并归档会话，保留安装缓存。验收要求生成完整的一页 PDF，不能用能力探测、下载成功或不支持提示替代。

## G3 日常使用

仅在空闲、已解锁、使用默认 DeepSeek Flash 云账号的 Mate 60 self 上显式运行。关闭其他操作，确认没有未保存的编辑。使用四轮真实对话，保留原有后台常驻选择。

```sh
python3 gates/run.py --tier G3 --only device-lab-daily --record --fail-on-skip
```

探针新建隔离工程，验证一次 read、一次 edit 与文件差异。生成期间回到桌面，断开测试转发 30 秒，采集前后台进程 PSS。回到前台后检查上下文，在确认会话全部空闲后停止并重启 App，再检查历史与口令。复述只拼接助手的可见 text 块，仍要求口令完全一致且无工具调用。推理块不能用作回复或完成标记。最后归档测试会话并清理工程。任务在后台是否已写入单列，不要求关闭常驻时系统持续调度。

`resumeWithBridgeMs` 包含 HDC 启动、系统任务状态确认和转发恢复。该数值不代表屏幕绘制时间。当前转发中断只模拟客户端断连。测试不切换手机网络，不修改权限、账号或后台常驻设置。

## G2 扩展体系

在已启动普通 profile 的专用回环模拟器上运行。要求未配置 MCP，官方插件市场初始关闭且无用户索引，无并行操作。测试使用隔离的工作区、回环 Chat Completions、MCP、市场和 npm 服务，不需要模型账号。测试中会重启应用、替换测试配置并在结束时恢复。UI 用例会关闭引导。停机恢复原始配置文件后，启动时只读核对引导设置和文件字节。此组用例不接受真机。

```sh
python3 gates/run.py --tier G2 --only extensions-session,extensions-market,extensions-discover --record --fail-on-skip
```

覆盖范围见[扩展合同](../docs/architecture/seams/extensions.md)。公开索引、第三方认证和真机模型另验。

## 插件页响应时间

`MH_DSH_ROOT` 指向合并普通 self 或 Store HAP 所有 `dsh-layer-*.zip` 后的 `dsh/` 目录。指定构建使用的 Node 运行逐包比对。G1 的 `host-contracts` 同时检查分层索引及抽屉动画。G2 用已完成解包、未改动默认插件集且无并行任务的专用回环模拟器。

```sh
python3 gates/run.py --tier G1 --only installation-meta,host-contracts,patch-rehearsal --record --fail-on-skip
python3 gates/run.py --tier G2 --only entry-performance --record --fail-on-skip
```

按客户端顺序，先读取插件清单，再并发读取包和条目。并发阶段开始 80 ms 后请求自动化目录。五轮取中位数，插件两阶段合计不超过 300 ms，期间的自动化读取不超过 160 ms。检查实时条目、展示内容一致性和只读保护。首次安装解包、实际画面及真机时间单独报告。

## 移动文件

在已解出的普通包 DSH 层设置 `MH_DSH_ROOT`，用构建 Node 运行 G1 `mobile-files,patch-rehearsal`。将 `MH_EMULATOR` 指向专用回环模拟器，运行 G2 `mobile-images,mobile-files-session,extensions-session`。临时回环服务和单次审批只在模拟器使用。原生选择、分享和草稿恢复另按[移动文件合同](../docs/architecture/seams/mobile-files.md)实测。
## 上游装配合同

升级先按[升级规范](../docs/architecture/upstream-upgrade.md)保留旧锁，逐项核对特性及增删记录。G1 `guidance-docs` 在浅克隆上也能检查清单。与旧提交对账需在有基线历史的仓库单独执行 `upgrade_check.py --base`。

解包同一候选的核心层和可选层，把 `MH_DSH_ROOT` 指向含 `node_modules` 的 `dsh/`，`MH_DSH_LAYER` 指向含 `dsh-chunks.json` 的原始层。上游升级时先执行 `python3 scripts/adaptation/anchor_scan.py --map`。此时用装配后的 Host 钩子记录实际目标，并在归档里逐项检查唯一命中。执行 `python3 gates/run.py --tier G1 --only host-modules,host-contracts,installation-meta,mobile-files,patch-rehearsal --record --fail-on-skip`。其中 `host-modules` 逐个加载并解析改写结果，受限配置的编译检查不代表 AppGallery 包已通过运行验收。
