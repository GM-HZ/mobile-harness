# 0.5.17 · 工作区命令和依赖

从 0.5.16 的 `ee1397f` 继续，分支 `codex/harmonyos-0.5.17-workspace-tools`，候选源码 `ebfb4cb`，DSH 0.3.0-rc.1，签名 self build 128。未改默认隔离、签名策略、会话权限或本地推理冻结范围。未推送、合并或发布。

## 真实项目复核

- Mate 60 build 127 相同工作区的 Git 本地克隆退出 128，显式指定 Git 子命令成功。build 128 在 Git 执行目录补上已签名工具的入口，以普通 Git 克隆命令加 `--local --no-hardlinks` 验证文件和提交号一致。未验证公网克隆。
- 受管非流式 Bash 保留 PATH 内已有命令。随包 pnpm 默认按复制布局安装纯 JS，禁用安装脚本。真机在新项目内离线安装临时打包的依赖，检查非链接目录、未运行脚本、require 返回 42。不承诺任意原生包或安装脚本。
- tsc 优先项目依赖，缺失时 self 核对完整按需工具链的版本和文件摘要。真机无项目依赖时正确样本通过，错误样本失败且报告 TS2322。无缓存模拟器返回缺少编译器的提示，未触发自动下载。
- **Node 子进程问题仍未解决**。同次构建的模拟器子进程和默认测试通过，Mate 60 从 127 到 128 仍是 spawnSync 返回 EACCES、默认 node --test 退出 1。单独显式使用 --test-isolation=none 通过。临时项目全部删除。没有改写用户命令、自动重试失败测试或将单进程结果当成默认隔离通过。
- 真机伴随 `embedded loader descriptors: No such file or directory`，受管进程看不到自身 fdinfo。现有补丁在读取描述符失败时上报该诊断。Python 启动 Node 查询版本成功，运行表达式的 5 秒样本超时。尚不足以证明每种失败来自同一系统调用。当前使用固定预构建的 PRoot，缺少匹配的已打补丁源码树和 talloc 静态输入。未更改描述符清理、授权或系统安全策略。

## 门禁与证据

[设备项目、G0 至 G4 证据](../evidence/device-lab/20261213-0517-128-mobile.json) · [本地构建](../evidence/release/0.5.17-ebfb4cb30e27f72582941d7c741d7ca23ddac86b.json)

G0/G1 共 13 项，G1 专项 5 项，G2 workspace-tools-session、mobile-files-session、extensions-session 通过。G4 通过 Store、self 与 AppGallery 本地包检查。设备绑定的调试签名不用于公开分发。self 包位于 `.build/stable/128/self128-signed.hap`，513,795,427 字节，SHA-256 为 `313360d31a873d1778db13795efa52d91b3d906cacea83ee3d7677ba7f978b72`。

Mate 60 安装前首次不在前台，确认恢复空闲并解锁后继续。保留升级后 413 条旧会话、87 个旧工作区目录和引导状态均核对通过。G3 verify、exec、overlay、coding、daily、lsp、office 全部通过，短后台任务回前台前完成，恢复连接 550 ms。日常抽样空闲 PSS 687.7 MiB。上述门禁不替代未通过的 Node 子进程专项。
