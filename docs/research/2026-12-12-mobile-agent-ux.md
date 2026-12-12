# 手机上的一次编程任务，哪一步最容易中断

2026 年 12 月 12 日 · DSH MH 0.5.5 · [下一轮计划](../work/2026-12-12-056-mobile.md)

**优先查用户离开后能否放心接手同一项任务。** 一次常见的操作是输入中文需求，切出去复制报错，回来确认命令，再看改了哪几行。任何一步误发、重复执行或丢掉草稿，都会抵消启动省下的几百毫秒。这里按中断代价和验证缺口排序。项目缺少使用频率统计和用户访谈，场景优先级仍是待验证的产品判断。

## 从现有证据出发

- [Mate 60 对照试验](../work/2026-12-12-055-daily.md)中，正文就绪的中位数从 4.916 秒降到 4.690 秒，Host 从 3.341 秒到 3.376 秒。五次短切换回到前台的回调中位数为 238 ms。**回调、正文就绪和能开始输入是三个时间点。** 样本支持暂缓专项提速，不能由此认定技术上限。
- [主线复测](../evidence/device-lab/20261212-055-main-recheck.json)中，退到桌面 30 秒期间编辑已写入，回来后一次读、一次改、一次结束，重启后能接着聊。另一次[分支测试](../evidence/device-lab/20261212-055-mate60-build110.json)在桌面停留 300.2 秒，返回后能复述首轮口令。这两类用例验证了执行记录和会话连续性。移除 HDC 转发未切断手机网络，模型调用也没有连续运行五分钟的计时证据。
- [编程探针](../../tests/smoke/mate60-coding.py)通过协议拒绝、单次允许，再检查文件变化。[日常探针](../../tests/smoke/mate60-daily.py)直接提交提示词。两者都无法证明真实输入法、点击目标、视口恢复和长行阅读体验。仓库 issue 检索也未提供可用于排序的用户反馈。

## 同类产品里值得借鉴的操作

| 用户动作 | 官方资料能确认的行为 | 对 DSH MH 的启发 |
| --- | --- | --- |
| 发任务后离开 | [GitHub Mobile](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/cloud-agent/use-cloud-agent-on-mobile)从仓库发起任务，之后可从会话入口查看执行和产出。 | 先让返回者认出项目、会话和本次进度。它的云端执行条件不能推导出鸿蒙后台保证。 |
| 只批准眼前的请求 | [Codex 移动审阅与权限](https://developers.openai.com/blog/mastering-codex-remote-for-engineering)把命令、授权范围和按文件阅读差异放在处理任务的过程中，长行可折行。 | 在小屏也能核对命令末尾和文件归属。保留本机现有授权范围，不增加常驻授权。 |
| 判断断连后的状态 | [Claude Code Remote Control](https://code.claude.com/docs/en/remote-control)说明连接丢失不能说明进程是否还在工作，差异范围也可能包含已有编辑。 | 分开核对连接、回合、审批请求和文件状态。DSH MH 的 Host 就在手机里，返回时先向原会话核实结果。 |

## 用锁定源码核对入口

上游按 [versions.lock.json](../../versions.lock.json) 的 DSH 0.2.2-rc.5、子模块 `9c2670d` 只读检查。以下路径相对于 [DSH 客户端源码](../../vendor/repos/dsh/packages/client)，不能把上游已有机制当成本轮的新功能。

| 环节 | 已有行为 | 真机需要补的部分 |
| --- | --- | --- |
| 写到一半去复制日志 | `ui-conversation/src/client/input/editor/keymap.ts` 有组字保护，`ui-conversation/src/client/stores.ts` 按会话恢复草稿。 | 分别走空白页和已有会话。确认候选、换行、粘贴、切换会话后核对文本。空白页没有会话 ID 时单独记录，不能承诺重启可恢复。 |
| 翻看生成中的历史 | `ui-chat/src/client/chat/use-chat-reading.ts` 区分跟随末尾与回读，保存阅读位置。 | 一边生成一边往上翻，收放键盘后返回，检查原段落是否还可见。对照继续跟随末尾的情况。 |
| 等待批准 | `ui-approval/src/client/ApprovalCard.tsx` 按请求标识管理动作。`ApprovalPanel.module.css` 让详情滚动，按钮行单独布局。上游[审批测试](../../vendor/repos/dsh/apps/web/tests/approval-composer.e2e.ts)的长内容检查使用 900 × 700 和 900 × 1000。 | 小屏短视口、待审批时回桌面、连续点按、已经失效的请求。权限拒绝必须始终可达。 |
| 看完改动继续追问 | `ui-deliverables/src/client/ChangedFiles.tsx` 支持点击文件行，`ReviewTab.tsx` 已支持自动换行。 | 不依赖悬停。用同名不同目录文件和一处用户预先编辑验证来源、折行、返回位置。 |
| 系统返回与页面重连 | [Index.ets](../../apps/harmonyos/entry/src/main/ets/pages/Index.ets)处理登录、隐私、声明和恢复页等返回。未见 GitHub 账号页的单独返回分支。[ForgeAccount.ets](../../apps/harmonyos/entry/src/main/ets/pages/ForgeAccount.ets)的「返回会话」会按阶段取消待处理登录。 | 并排比较系统手势和页面按钮，确认取消与迟到回调的结果。代码路径差异已确认，尚未在真机确认是否造成错误退出。 |

## 窄屏试验

只测简体中文「拒绝」「允许一次」两项。用 Chrome 158 的临时离线页面加载上述审批样式和 `ui-primitives/src/Button.module.css`，按组件层次构造无图标的两按钮样本。全局 border-box，字号 14 CSS px，主会话两侧各留 16 px，放 30 行模拟路径让详情区滚动。用 DOM 矩形读取外层、正文和按钮高度。固定清单与[测量结果](../evidence/ux/20261212-055-approval-layout.json)可用于复核。

| 条件 | 测量 | 如何解释 |
| --- | --- | --- |
| 宽 320、360、390、430、900 CSS px | 两个按钮均高 36 px，标签均为一行，左右未越界 | 暂不为水平空间重排按钮。 |
| 长详情，宽 360 | 详情上限 336 px，含上下留白的整体高 460 px | 若实际分给审批区的高度只剩 320 px，整体比可用空间多 140 px。须核对 ArkWeb 是否已收键盘、外层是否能滚动。 |
| 同样本，试算高度上限 | 可用高度 320 / 400 px 时，正文限到 196 / 276 px 后整体正好容纳，正文仍可滚动 | 只验证布局思路。实现需测量实际剩余高度，不能硬编码样本的 124 px 差值。 |

这是隔离样式实验，未加载完整应用，也没有在手机上复现遮挡。[OpenHarmony 的 Web 键盘避让说明](https://github.com/openharmony/docs/blob/master/zh-cn/application-dev/reference/apis-arkweb/arkts-basic-components-web-attributes.md#keyboardavoidmode12)指出页面级 RESIZE 会影响 Web 侧配置。先记录真实可见高度和焦点，再决定改哪一层，避免双重压缩。[UI Events](https://www.w3.org/TR/uievents/) 与 [CSSOM View](https://www.w3.org/TR/cssom-view/) 分别给出组字和视觉视口的测试依据，不能代替实际设备输入。

`InputBar.module.css` 的附件和主操作尺寸为 28、34 CSS px，`ReviewTab.module.css` 的工具按钮为 28 CSS px。这些是样式尺寸，实际点击范围需要测量。可参考 WCAG 2.2 [最小目标尺寸及间距例外](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html)和[增强目标尺寸](https://www.w3.org/WAI/WCAG22/Understanding/target-size-enhanced.html)。建议优先让发送和审批可点击区域达到 44 × 44 CSS px，互不重叠。44 是体验目标，不据此断言现有界面违规。
