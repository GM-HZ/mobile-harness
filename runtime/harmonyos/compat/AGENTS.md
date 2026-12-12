# HarmonyOS 兼容层

## 规则

- 在 [seams](../../../docs/architecture/seams/README.md) 记录上游 provider、slot 或配置不能满足需求的原因。复用 Host/guest 已有能力，新增 npm 依赖须走补丁与 lock。
- 同步 `adaptation/compat.json` 和 [兼容清单](../../../docs/architecture/compat-layer.md)。每项须有真实引用的 consumers、已注册 gate 和决策。G1 的 `compat-inventory` 校验文件、引用、gate ID、文档小节及决策枚举。
- 决策取 `keep-compat`、`upstream-seam-candidate`、`migrate-patch` 或 `converged`。候选项写 `seamEvidence`，上游提供扩展点后按 `adaptation/convergence.json` 迁移并标为 `converged`。
- 纯逻辑如 Forge 命令守卫、registry 来源进 `scripts/adaptation/compat_contracts.py`。提供至少一条 G2/G3 行为用例，能用夹具时用回环模拟器。
- Office 无 JIT 进程的 `needsArkWeb` 仅请求独立探测。上层拿到实际返回值 42 和共享内存后才能准备引擎。
