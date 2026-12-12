# Host 依赖索引与代码导航交付

## 安装范围

依赖锁为 `runtime/harmonyos/dsh/package-lock.json`，DSH 版本为 `0.2.2-rc.5`。装配后以最终布局中的 package.json 和核心模块为输入，构建工具调用锁定的 `@deepseek-ai/dsh-app-boot` 的 `createRuntimeResolution`。不读用户 profile。生成的路径均相对安装目录。

- `installation-scope.patch` 只在当前安装锚点且无跳过的 bundle 时复用 `mh-installation.json`。可选层未装完时缺少的包触发原始扫描。用户 profile、链接目录、插件安装和热更新保留上游解析。非 SEA 目录规范化使用 Node 原生 realpath。
- `index-host.mjs` 用构建机的 Node 解析静态 ESM 导入，不执行被索引的源码。仅记录核心层两个已知模块之间的无属性导入。普通 Host 仅在启动期间使用 `mh-esm.json`。Office 适配优先，其余导入仍走 Node，恢复模式不用静态导入表。AppGallery 裁剪不同，两个索引均排除。
- 变更上游、构建 Node、条件导出、分层或应用补丁后重建索引。用构建工具和真机验证两种解析结果。上游提供安装图预编译接口后，优先换用上游接口。
- 移动配置关闭会话与桌面遥测，两者的底层 `otel` 服务也不挂载。恢复上报前需要一起评估依赖和隐私边界。

## self 上的 LSP

插件管理器仍持有内置 `@mobile-harness/lsp`。仅 self 采用 `HARMONY_LSP_DELIVERY=on-demand`。Store 和显式 lab 配置使用 `bundled`。AppGallery 不开放此入口。Host 的主 TypeScript 副本保留。

1. 在插件管理器启用该 bundle。仅 self 的 `self-lsp-enable.patch` 在 `@deepseek-ai/dsh-plugin-manager` 的 `setBundleEnabled` 写入选择之前调用 `prepare.mjs`。用户禁用后保留已下载内容，启动和恢复时不发起下载。
2. 只从 npm 官方 HTTPS 地址读取 Pyright、TypeScript 和 typescript-language-server 的锁定版本。三个包都以应用权限运行。校验 SHA-512、归档大小、普通文件路径和运行时 SHA-256，不执行 npm 脚本，不获取原生扩展。版本目录与旧可选层分离，校验通过后同目录改名发布。失败时不变更启用选择。进程中断后未发布的临时目录不参与解析。
3. 配置通过已有签名程序清单选择绝对路径 `/bin/node`，不依赖 shell 的 PATH 搜索。语言服务在首次实际查询时启动。用户更改的其他命令继续按现有规则解析。流式子进程保留 Host 工作区路径和上游取消机制。签名 Mate 60 上原先的 socketpair 会导致 Shell 启动失败，改为每个标准流各用一条匿名管道，退出状态另走独立通道。
4. 在 self 上，TypeScript 语言服务另起带 IPC 的进程会收到 EACCES。`self-ts-worker.patch` 将锁定 CLI 的这一个进程工厂改成 Node Worker，仍运行相同 `tsserver.js`，消息走独立通道。构建机排练补丁，并随签名包提供唯一的修改片段和最终摘要。安装器只在 SHA-512 校验后应用一次，再验证修改后的 CLI 与构建机逐字节一致。上游支持传入 Worker 工厂时移除补丁。Worker 与语言服务共享进程权限。
5. 若旧 profile 已启用而新版本目录缺失，先关闭并重新启用以显式安装。运行时新增接口前，保留此升级限制。上游提供 bundle 准备钩子后迁移该补丁。

## 验收

G1 执行补丁排练、安装器错误与缓存合同、启动超时合同。G2 使用专用 Store 模拟器核对插件安装、禁用与恢复。G3 的 `device-lab-lsp` 验证 Mate 60 self 启用、重启、两种语言的实际定义跳转、关闭后重启和复用。首次下载和已有缓存要分开记录。G4 打开 HAP 内所有 DSH 分块和可选归档核对各变体的入口与语言服务。
