# 原生运行时

## 规则

- guest 绑定是编译期数据，由 `poc.c` 的 `packaged[]` 按 stage 限制，或生成 `guest-tools.inc` / `guest-libs.inc`。禁止在 shell 临时 mount。`MH_SELF_BUILD` 保持编译期隔离。
- N-API 扩展使用打包 Node 的 headers 和 ABI，显式处理 `.node` 缺失的 `libnode.so` 依赖。AppGallery 的 CMake 禁用 Workflow 和 PTC，Image Kit 与原生搜索桥匹配 Host Node-API ABI。
- 嵌入式 Node 在普通、安全、冷、热启动均使用 `--jitless`。fd 和映射成对释放。Mate 60 沙箱拦截 `close_range`，Workflow、PTC 和 shell 子进程分配 IPC 描述符后用 `child-descriptors.h` 清理继承项。
- 原生改动保留可诊断且脱敏的错误，提交前移除临时探针、日志和调试符号。验证 self 打包、Store/self 形状及对应 G3，记录到 `docs/evidence/device-lab/`。改自建宏同跑 `store_build_check.py` 与 `variant_check.py`。shim/loader 改动必须有签名真机证据。
- 普通包的主 Host 单独设置 V8 新生代半空间。调整时同时测同机启动和连续任务 RSS，保持工作区 Node、Worker 和 AppGallery 参数独立。
- 流式命令的标准输入、输出、错误各用一条单向管道。父进程写 stdin，子进程读 stdin，退出状态独立。改动后用 Mate 60 的 G3 LSP 做双向通信验收。
- `MH_OFFICE_ARKWEB` 仅用于按需版。保持 Host 与该版 Office 进程无 JIT，保留 broker 配额与回收。
- 受管 Shell 的用户目录与工作目录分离。PRoot 占位目录要重复绑定，不覆盖可用目录，见[移动文件合同](../../../docs/architecture/seams/mobile-files.md)。
- DSH 升级时同步原生挂载目录和 ArkTS 解包目录，核对 N-API 依赖的 musl 文件和哈希。Host 与工作区 Node 的 ABI 和输入分开核验。
- 空闲回收入口限普通 Host，载入 DSH 前取走全局引用，不传给工作区或受限配置。保留自适应老生代上限。
- 保持 workspace-tools.bash 限于非流式受管 Bash，避免改变 LSP 与 MCP 的协议流。新增 Git 子命令绑定同步打包脚本与 guest-tools.inc。
- guest-python.inc 仅限 self，来自锁定的工作区 wheel。签名库路径字符串按实际长度分配，禁止按库数量扩大启动器线程栈。
- 仅内置按需 TypeScript 服务可省略 Python 扩展的双路径绑定。Pyright、MCP、工作区命令保留完整绑定，验证两种语言实际跳转。
