# Mobile Harness 开发指令审计与对照记录

2026-12-12，基线 `483916a686212106bd8945aa0c7f520ea8247a60`。这是一次开发工具审计记录，当前规则由[仓库入口](../../AGENTS.md)及其指向的模块维护。

## 改动前的加载清单

以仓库根启动、当前检出和 Git 跟踪的 760 个路径为界。对照 `git ls-files`、含隐藏文件的本地查找、配置键、引用和装配结果。构建缓存、依赖、旧检出与未跟踪的嵌套仓库不算本项目指令。

| 来源 | 何时生效 | 处置 |
| --- | --- | --- |
| 客户端的系统、开发者指令，技能目录，当前对话及其摘要 | 会话环境提供，具体可见范围由客户端控制 | 仓库无法覆盖。历史对话的设备选择、上传许可和任务状态均不写成通用授权 |
| 根 `AGENTS.md` | 本次会话已收到。按 [Codex 的目录发现规则](https://learn.chatgpt.com/docs/agent-configuration/agents-md)，从项目根到启动目录组成链 | 精简常驻内容，显式覆盖从根目录跨模块编辑的情况 |
| `docs/architecture/{framework,feature-roadmap}.md` | 旧根指令及 README 每次改动要求顺序通读，属于指令要求的读取 | 分别按分层、升级、能力判断触发。保留架构、路线图及待办 |
| 目录 `AGENTS.md` 共 9 份 | `apps/harmonyos`、`docs`、`gates`、`packages/dsh-host`、`patches`、`runtime/harmonyos/{compat,native,packaging}`、`tests/smoke`。在启动目录链上或按修改范围读取 | 旧根枚举漏了 docs。打包规则还管辖 `scripts/build`，门禁规则跨到 `scripts/adaptation` 的门禁脚本 |
| README、架构索引、seams、compat、发布手册、gates/README、变体和锁文件 | 按任务引用，G1 读取部分文件做检查。CI 读取文件不等于注入提示词 | 修复索引和命令，按职责引用已有材料 |
| `docs/work/` 38 份、架构目录的 11 月 20 日计划、`docs/evidence/` 285 个已跟踪路径 | 计划、历史、证据。冻结期验收仍引用 11 月 21 日文档第 2 节 | 保留原件。旧构建号与旧验收记录不代表当前版本或授权 |
| `CLAUDE.md`、`SKILL.md`、`AGENTS.override.md`、本地指令叠层、Cursor / Copilot / Gemini / Windsurf 规则、项目级 Codex / Claude 配置、Memory 文件、独立 system / developer 提示模板 | 自有项目未发现生效入口。用户级 Codex 指令文件为空，配置中本项目仅见信任设置 | 没有项目 Skill 需要拆分，无需新增代理文件。未读取私人会话库或修改全局、插件和 IDE 配置 |
| 8 个 gitlink 中的上游指令 | DSH 子模块含 30 份 AGENTS、4 份 CLAUDE、33 份 SKILL，含快照、样例与开发技能。dshm 有 AGENTS，TypeScript、Pyright 有 Copilot 指令 | 不在本项目根目录加载链上。遵守 L0 只读，不修改供应商文件 |

### 手机端 Agent 的独立路径

- 锁定的 DSH `0.2.2-rc.5` 有 `dsh-system-prompt` 组装身份、运行时信息、工具及注册段，`dsh-agent-instructions` 处理用户和工作区指令链。核对了 `runtime/harmonyos/dsh/package-lock.json`、子模块的同名包及本地 `dsh-chunks.json` 装配层。工作区支持 AGENTS、CLAUDE 及 local 叠层，具体取决于 profile 和实际打开的目录。
- 本地普通装配层含 6 个 SKILL 资产（dsh-doc、4 个 Office 和 1 个 Windows ACL）。文件存在不能证明会话启用。Creator 的移动端提示改写在 `packages/dsh-host/dsh-native-web.cjs`，涉及 dsh-doc、无 shell 场景下的权限和安装验证。AppGallery 在 `packages/bundles/mobile/appgallery.patch.yml` 及 `scripts/build/harmonyos_appgallery.py` 限定插件和技能工具。
- 这些是产品的功能与权限合同。保留既有 profile、会话持久化、提示和技能实现。开发指令优化不改变手机用户的工作区、模型或工具。

## 判断依据与基线

[OpenAI 的技能与提示指南](https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra)支持按触发条件加载，将完成标准与操作权限说清楚。[GPT-6.3 指南](https://developers.openai.com/api/docs/guides/latest-model?model=gpt-6.3-astra)强调使用相同任务对照并保留产品所依赖的要求。[CTXbench 论文 v3](https://arxiv.org/html/2602.11988v3)在 Python 项目发现额外探索和测试会增加成本，文档长度本身不能预测成功率。实验没有覆盖本仓库或 Astra 6.3，不能照搬论文的改善幅度。

历史提交 `1600bb3`、`a3ce284` 将框架规则和冻结期验收写入仓库，没有证据能把某条规则归因于特定旧模型。把固定阅读顺序、每文件全量重测、重复清单视为待验证的流程负担。未发现强制全库搜索、子代理委派或强制并行的项目指令。设备安全、签名边界、不可推断的兼容性约束与合并验收不按模型能力删除。

基线默认 G0/G1 全部 12 项通过，但 `guidance-docs` 把链接文本当作目标。架构索引的两条规则链接一条指向错误层级，另一条落到不存在的 `docs/docs/AGENTS.md`。另有管道形式的 suite 示例、缺秒数的解锁等待、未加 `--record` 却称自动记账、生成器并不支持的 `--check`。这些问题作为对照样例。

## 逐项处置

编号对应基线版各文件。合并重复清单时保留其中独有条件。所有 10 份指令仍在原位。

| 基线来源 | 保留、改写及去向 |
| --- | --- |
| 根文件 · 必读、阶段 | 删除固定顺序与目录枚举。按目标目录找规则，构建和门禁脚本显式跨目录指向。保留冻结、先写理由并确认解锁、独立分支、合并前 G2 和合并后 G0–G3 留证 |
| 根 1、7 | 保留 manifest 全覆盖、锁图、升级排练和全门禁。新增文件先入 Git 索引。具体 pin、哈希、gitlink 由 G0 的 `adaptation-verify`、`manifest-fresh` 校验 |
| 根 2、9 | 保留上游只读、扩展点优先、包补丁次之、运行时改写须有锚点、合同和迁移目标。分层、禁止把业务塞进启动器、落点不明先写方案见框架及模块 |
| 根 3、4、8 | 保留能力门禁、同提交同步受影响合同及状态。交付合成一条命令，显式记账、跳过报错。设备、Forge、发布证据和重跑覆盖风险移至门禁手册 |
| 根 5、6 | 保留发行隔离、两项变体校验、凭据与夹具边界。明确已有数据、真机覆盖和外发授权 |
| 根 · 常用命令、DoD | 删除复述前文的清单。G2/G3 选例移至门禁手册，G4、升级、周报分别归发布手册、框架第 6 节和 RSI。将要求整个工作树干净和无条件推送改为检查本次差异并按授权交付，避免顺带提交他人文件或外发本地历史 |
| docs · 分层、写作、入口、验证 | 保留事实归属、中文、标识符、脱敏及证据引用。去掉行数配额、根规则副本和重复测试命令。入口、必需章节与索引由现有 G1 `guidance-docs` 校验，CI 接线归 `workflow-check` |
| Host 1–4、5–7、8 | 合并补丁顺序。保留注入时序、全局字段所有权、shell 转义、Forge 合同、签名启动路径、AppGallery profile。由 `host-syntax` 批量检查语法，去掉每文件重复跑 G1。要求改写显式跑可选 `host-contracts`，继续按影响补设备用例 |
| patches 1–6 | 保留单一职责、`-p1`、marker/removed、锚点、仅装配一次、缓存键、真实构建及 G2/G3。由 `patch-targets` 查索引，另跑锁定包排练。修正迁移清单里不适用的 pnpm 流程 |
| compat 1–7 | 保留 seam 判断、真实消费者、依赖边界、四种决策、候选证据和退出条件。文件、引用、枚举交 `compat-inventory`，纯逻辑进 `compat-contracts`，设备行为留 G2/G3 |
| native 1–8 | 合并清单，保留编译期绑定与开关、调试清理、fd 和映射、ABI、AppGallery、jitless、IPC 和 Mate 60 限制。保留形状检查与签名真机要求 |
| packaging 1–7 | 保留固定输入、装配次序、变体、预算、许可证、诊断、签名清单与覆盖安装。补丁细节改链接，构建要求针对打包行为 |
| App 1–9 | 保留装配边界、原子标记、回退、插件快照、权限、远程与隐私、鲸鱼界面、版权、Node 参数、旧工具清理和启动专项验收。合并重复的 rawfile 检查 |
| smoke 1–7 | 保留独立 DONE、诊断、设备隔离、120 秒、脱敏、finally 和归属检查、命名。多设备与等待参数统一查门禁手册 |
| gates 1–8 | 修正生成器、周报统计粒度、可选项、跳过与重试说明。保留本机留证、USB 目标和发布范围。示例中的门禁 ID 对照注册表检查 |
| README 和按需引用 | 去掉第二套必读清单。修正架构索引，补齐 3 份 seam 入口。用现有补丁、装配合同和 CI 校正旧启动改写、旧发布示例及计划状态。保留历史决策和能力待办 |

`inventory.py` 将部分模块指令也纳入哈希。此次 manifest 差异限于 5 份指令文件、App 目录摘要、生成基线和 2 个开关的文本命中位置。锁文件、开关定义、工作流和运行时代码均未修改。

## 前后对照

候选代码为 `84c545a5147b54ddfed86b4d0b1eb4448a9da47f`。[原始数据](../evidence/agent-context/20261212.json) 中每个文件的两个数依次为基线、候选。用 tiktoken 0.14.0 的 `o200k_base` 对 UTF-8 全文逐文件编码并求和，当前工具没有 `gpt-6.3-astra` 的独立映射。统计不含系统消息、技能目录、对话、源代码、工具输出、缓存折扣或推理 Token。

| 比较范围 | 改前 | 改后 | 降幅 |
| --- | ---: | ---: | ---: |
| 从根目录启动的项目指令 | 1,304 | 663 | 49.2% |
| 按规则开始修改前的公共阅读量 | 6,106 | 663 | 89.1% |
| 10 份 AGENTS 全部相加，仅看维护规模 | 5,969 | 3,238 | 45.8% |

旧版公共阅读量由根指令、框架 2,128 和能力矩阵 2,674 构成。后两份是要求主动读取的文档。新版保留两份全文供按需查阅，框架增至 2,159，能力矩阵为 2,455，门禁手册从 357 增至 698。根目录只读问答不能拿旧版三份合计当作自动注入量。

### 代表性任务

以下为固定任务下的文档选取与人工核对。每行在上述公共阅读量上加表内材料，每份最多计一次。模块名指该模块的 AGENTS。旧版已计入的框架和矩阵不再重算。对可能跨多层的任务保守地计入整份参考文档。核对项为可从材料直接执行或得到的要求，缺失、目标错误或参数无效均计 0。

| 任务与材料 | Token 改前 → 改后 | 逐项核对标准 | 满足项改前 → 改后 |
| --- | ---: | --- | ---: |
| 修正文档索引，docs + 架构 README | 7,466 → 1,366 | 根规则、文档规则两个标注分别指向正确文件 | 0/2 → 2/2 |
| 维护两个已有 Host 桥，Host | 6,690 → 961 | 语法覆盖两文件、保留签名 packaged spawn | 2/2 → 2/2 |
| 维护锁定的包补丁，patches + 框架 | 6,407 → 3,046 | 目标索引同步、锁定 tarball 排练 | 2/2 → 2/2 |
| 维护真机 verify 探针，smoke + 门禁手册 | 6,910 → 1,608 | 示例参数合法、夹具隔离、只清理自有目录 | 2/3 → 3/3 |
| 交付门禁改动，gates + 门禁手册 | 6,895 → 1,622 | 默认合并命令写 RSI、跳过时报失败 | 0/2 → 2/2 |
| 调整启动恢复流程，App + 门禁手册 | 7,096 → 1,767 | 保留正常快照、pending 归零、nightly 与 G3 | 3/3 → 3/3 |
| 检查打包输入，packaging + 发布手册 | 7,456 → 1,828 | 输入锁定、Store 隔离、许可证随包 | 3/3 → 3/3 |
| 核对发行范围，仅加发布手册 | 6,954 → 1,511 | 提交一致、0.5.0 预览范围 | 2/2 → 2/2 |

合计 14/19 → 19/19，反映选定文档对约束的覆盖。核对标准包含本次已知缺陷，未经独立盲评，不能解释为 Astra 实际遵循率。涉及设备和构建的行只评估任务指引，未假定它们在真机成功。

### 实际回放、成本与延迟

- [离线脚本](../../tests/bench/agent-context.py) 检查入口和设备参数，向真实 G1 检查器注入内存中的文档变更。基线 2/9，候选 9/9。两版均接受合法门禁组合、拒绝移除模块标题。新版还修复两条使用路径，能拒绝混入无效 ID、正文冒充章节、有效但指错的索引、断链和记账参数缺失。设备检测被替身截断，未连接手机。
- 两份未改动的 Host 文件为 `dsh-harmony-http.cjs` 与 `dsh-harmony-fs.mjs`。旧规则每份各跑一次 `node --check` 和 G1，最后补一次 G0。新规则只跑一次 G0,G1。顶层进程 5 → 1，门禁执行 22 → 12，覆盖相同 12 个不同 ID，均通过。两种流程各连续 3 次，计时均用 `--fail-on-skip` 和独立的 `--evidence-dir`，排除台账写入。中位数 3.403 秒 → 1.773 秒，下降 47.9%。这是本机验证阶段的样本，受缓存、负载与先后顺序影响。
- 候选提交另用正式命令加 `--record`，默认 G0/G1 12/12，显式 G1 `patch-rehearsal` 与 `host-contracts` 2/2，分别覆盖 5 个补丁、6 个合同。无跳过或重试。两条记录在 [RSI 台账](../evidence/rsi/ledger.jsonl)，原始门禁日志按仓库规则本地保存。
- 用现有 build 80 普通包做只读检查，`store_build_check.py` 和 `variant_check.py --variant store` 均通过。对已归档的 `v0.5.0`，`release_gate.py` 在 `aa4653f` 的 Store 范围通过，要求全变体或改用 `483916a` 均被拒绝。它们只校验既有样本，本次未构建、发布或执行 G2/G3。

### 复现

从仓库根执行。旧版取最小可信快照，使用相同脚本，基线预期返回 1。该快照不包含工作区数据，无需新建 worktree。

```sh
python3 tests/bench/agent-context.py
baseline=$(mktemp -d)
replay="$PWD/tests/bench/agent-context.py"
git archive 483916a -- '*AGENTS.md' 'docs/architecture/*.md' gates/README.md gates/registry.json \
  scripts/adaptation/guidance_check.py scripts/adaptation/device_lab.py | tar -xf - -C "$baseline"
(cd "$baseline" && python3 "$replay")
```

在单独的 Python 环境安装 `tiktoken==0.14.0` 后可独立复核每份材料的编码计数。

```python
import json, pathlib, subprocess, tiktoken
data = json.loads(pathlib.Path("docs/evidence/agent-context/20261212.json").read_text())
enc = tiktoken.get_encoding("o200k_base")
for path, counts in data["files"].items():
    for i, key in enumerate(("baseline", "source")):
        raw = subprocess.check_output(["git", "show", data[key] + ":" + path])
        assert len(enc.encode(raw.decode("utf-8"))) == counts[i], path
```

## 剩余风险与未验证项

- 当前会话已加载旧版指令，后续新会话才可观察新的默认加载行为。不同客户端的目录发现、用户自定义配置、远程记忆、手机 profile 和技能激活情况可能不同。未读私有聊天库，也未检查其他用户或设备的全局文件。
- 目录指引依赖正确判断任务边界。跨层任务可能多读或漏读，尤其是脚本目录。G1 检查约定格式的二级标题、内联本地路径和单行门禁示例，不能验证文字语义、所有 Markdown 语法、片段锚点或设备权限。
- 未调用外部模型或派生其他 Agent。无法给出 GPT-6.3 Astra 生产环境的端到端完成率、实际账单、推理开销和延迟。后续若做线上对照，固定模型、推理设置、权限和缓存条件，在隔离会话重复相同任务，用独立验收测试判定完成并记录越权操作、调用次数、账单和耗时。
