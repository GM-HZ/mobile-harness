# Host 运行时 overlay

## 规则

- L1 启动器在 `dsh-client` 加载前完成注入。业务状态用参数或服务。跨模块注入的 `globalThis` 字段须就地注明所有者、生命周期及消费方。
- 新增或修改 `replacePinned` 等改写时，同步 `adaptation/anchors.json`、`scripts/adaptation/host_contracts.py` 和 `adaptation/convergence.json` 的迁移目标与优先级。按[框架第 5 节](../../docs/architecture/framework.md)更新装配层映射，显式跑 G1 可选项 `host-contracts`。
- 用 `quoteShellArgument` 转义参数，凭据不落盘。改 `__harmonyGh` 或账号桥先核对 [Forge 合同](../../docs/architecture/seams/forge-upstream-seam.md)。签名包固定走 `__harmonyPackagedShell` / `__harmonyProotSpawn`，不可回退到 streaming guest-shell。
- AppGallery 凭 `appgallery.patch.yml` 隔离 profile，仅装配该变体的组件，图片和工作区搜索走原生实现。
- G1 的 `host-syntax` 已批量执行 `node --check`。涉及设备行为再补对应 G2/G3 用例与证据。
- [启动索引](../../docs/architecture/seams/host-startup-lsp.md)只覆盖锁定核心模块。新增导入必须保留未命中、用户插件和安全模式的原始解析。绝对路径 Node 只认随包签名清单，裸命令继续走 PATH。
- Office Worker 先验证 WASM 实例化（self 按需版要求独立 ArkWeb 返回 42 及共享内存），再按当前 carrier 清单准备资源。不能凭旧安装器文件判断变体。能力失败与下载失败要分开报告，真机验收以实际生成的 PDF 为准。见[Office 合同](../../docs/architecture/seams/host-startup-lsp.md#office)。
- MCP 的命令适配在工作目录和环境校验后执行，保留逐参数引用与恢复模式限制。只解析选定目录中已安装的 Node 包，不能隐式安装或向父项目查找。见[扩展合同](../../docs/architecture/seams/extensions.md)。
- 保留现有配置与会话目录。Host 与子进程的 DSH_HOME 必须指向同一份数据，项目目录独立，见[移动文件合同](../../docs/architecture/seams/mobile-files.md)。
- 图片原生绑定在首次使用时加载，解析或写入失败不切换解码器。普通版与 AppGallery 的回退边界见[移动文件合同](../../docs/architecture/seams/mobile-files.md)。
- 上游升级时用实际解包的核心层跑 G1 `host-modules`，覆盖普通和受限配置。共享 PTC 请求保留授权限制，不得复用持久执行状态。无 JIT 的 HTTP 解析器须验证锁定源码与真实回环请求。
- 普通 Host 的活动信号只反映实时轮次是否非空，不写会话内容或标识。只在空闲期按堆增长回收，保持启动、执行及常驻偏好独立。
- Office 的逻辑转换器可长驻，工作进程按[空闲合同](../../docs/architecture/seams/host-startup-lsp.md#普通包的内存回收)释放。排队、启动和运行中的请求都算占用。
- HTTP 解析钩子注册后才能初始化随包 Undici，随后安装网页兼容层。保留显式代理。用未初始化的独立进程和真实网页工具复测。
- 运行环境提示走 systemPrompt.context。仅普通本机会话，按当次工作目录取值，不加入路径、配置、凭据或隐式探测。依赖清单与实际调用结果分开。
- 新项目入口、显式本地目录切换与命令使用同一工作区策略。目录切换用 DSH 文件系统解析实际目标，再交还上游原有校验和提交。远程执行主机和 `ensure` 沿用原有流程。
- 用户插件不进入核心导入索引。社区市场仅匹配[扩展合同](../../docs/architecture/seams/extensions.md#社区市场)中的 web 路径与模块形状，保留配置、恢复模式和全局网络状态。
