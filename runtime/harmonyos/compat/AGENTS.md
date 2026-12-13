# HarmonyOS 兼容层

## 规则

- 在 [seams](../../../docs/architecture/seams/README.md) 记录上游 provider、slot 或配置不能满足需求的原因。复用 Host/guest 已有能力，新增 npm 依赖须走补丁与 lock。
- 同步 `adaptation/compat.json` 和 [兼容清单](../../../docs/architecture/compat-layer.md)。每项须有真实引用的 consumers、已注册 gate 和决策。G1 的 `compat-inventory` 校验文件、引用、gate ID、文档小节及决策枚举。
- 决策取 `keep-compat`、`upstream-seam-candidate`、`migrate-patch` 或 `converged`。候选项写 `seamEvidence`，上游提供扩展点后按 `adaptation/convergence.json` 迁移并标为 `converged`。
- 纯逻辑如 Forge 命令守卫、registry 来源进 `scripts/adaptation/compat_contracts.py`。提供至少一条 G2/G3 行为用例，能用夹具时用回环模拟器。
- Office 无 JIT 进程的 `needsArkWeb` 仅请求独立探测。上层拿到实际返回值 42 和共享内存后才能准备引擎。
- `mcpCommand` 只处理本地启动器兼容，不能读取其他项目或在解析时下载依赖。G1 校验入口、版本和链接边界，G2 `extensions-session` 核对工具实际回传及错误脱敏。
- 受管 Guest Node 内存降级仅处理常驻内存统计被系统拒绝或缺失的错误。缺失项须显式标明，禁止伪造常驻值、改变测试隔离或吞掉进程错误。
- 受管 Alpine Node 的标准流只适配固定版本的三个常规描述符。升级时复核 Node 内部接口，保留 IPC、权限检查和失败码，不重试执行。同步 Worker 使用单独的启动文件，预加载合同须覆盖模块缓存。
- 社区市场只在普通 web 配置适配，核对插件自带 HTTP、全局调度器和包管理器的实际状态。包操作输出失败须等子进程退出再交还错误。见[扩展合同](../../../docs/architecture/seams/extensions.md#社区市场)。
