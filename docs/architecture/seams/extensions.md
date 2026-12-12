# 鸿蒙上的 Skill、插件与 MCP

适用 DSH `0.2.2-rc.5` 的普通 Web profile。self 和普通 Store 沿用同一套插件机制。AppGallery 的[受限配置](../../../packages/bundles/mobile/appgallery.patch.yml)停用插件管理和 MCP 管理。恢复模式不启动本地 MCP。

## 手机使用

- **Skill**　项目放在 `.dsh/skills/<名称>/SKILL.md` 或 `.agents/skills/<名称>.md`，文件开头的 YAML 包含 `name` 和 `description`。同名时前者优先，删除后回退。项目根按 DSH 规则取最近的 Git 根，没有 Git 时取当前工作目录。同一仓库中的两个子目录可能共享技能。插件也可向 `ctx.skills` 注册技能。技能中的命令仍需满足原有权限和运行时要求。
- **插件和市场**　在「插件」中启用官方插件市场，按提示重启。进入「发现」并添加信任的索引。确认包名、来源和版本后安装。市场和场景类插件与其他 bundle 共用 PluginManager，插件可以同时提供 Skill、工具和 MCP 服务。插件在应用权限内运行。安装期间禁止依赖生命周期脚本，依赖编译、桌面能力或未签名原生模块的包需要单独适配。发现页有条目只说明索引可读。
- **MCP**　沿用 DSH 的 `mcp-manager.servers` 和插件注册接口。支持 Node、Python 3 的 stdio 和 Streamable HTTP。HTTP 由 Host 连接，本地服务走随包解释器。凭据用 DSH 的凭据引用，不写入包、日志或测试数据。服务尚未列出工具时，Host 和页面都可能已就绪。停用会异步关闭连接和撤回工具。

例如，以下条目放在 `servers` 下。目录选择可信的项目，已安装的 `@example/echo` 需声明 Node 命令入口。

```json
{
  "echo": {
    "transport": "stdio",
    "cwd": "/workspace-native/demo",
    "command": "npx",
    "args": ["-y", "@example/echo@1.2.3"],
    "enabled": false
  }
}
```

鸿蒙未随包提供通用 npx 或 uvx。这里兼容 `npx [ -y | --yes | --no-install ] 包名[@明确版本] [服务参数…]` 的本地调用。只查指定工作目录的 `node_modules`，不向上查找，不联网安装，不执行安装脚本。`-y` 不放开下载。包名和指定版本须匹配。入口取 `bin` 唯一路径或与包同名的命令，限包内普通文件，拒绝链接。入口由随包 Node 运行，不能启动任意原生二进制。缺包、标签、版本范围或其他 npx 选项请改用 `node` 加已准备好的脚本路径。uvx 服务可用 `python3` 加已准备好依赖的脚本，或使用提供方的 Streamable HTTP 端点。

## 适配边界与验证

`dsh-skill-filesystem`、`dsh-plugin-manager`、`dsh-plugin-market` 和 `dsh-mcp-manager` 仍负责发现、安装和生命周期。MCP SDK 的 `stdio.mjs` 固定使用 cross-spawn，无法靠配置给鸿蒙增加命令解析。[Host](../../../packages/dsh-host/dsh-native-web.cjs) 在既有 `__harmonyMcpSpawn` 中先校验工作目录和环境，再调用[包管理兼容层](../../../runtime/harmonyos/compat/dsh-harmony-package.cjs)的 `mcpCommand`。命令参数逐个引用，保留 SDK 的管道、进程退出和清理语义。上游提供可替换的 stdio launcher 后迁移，避免再改 SDK。升级需复核 `env` 隔离、命令入口、插件卸载和连接回收。

G1 `compat-contracts` 验证命令映射、精确版本、越界、链接和诊断。G2 的 `extensions-session` 检查项目技能、工具回传、冷重启和停用。`extensions-market` 用专用回环索引和 npm 仓库安装组合插件，核对取消、升级、激活失败回滚和卸载后的可用工具。`extensions-discover` 覆盖 ArkWeb 的展示和取消。全部使用专用模拟器，前提见[门禁手册](../../../gates/README.md)。真机不安装夹具。G3 的 Office 与 LSP 各自验证一条真实技能和插件路径。不能据此推断任意第三方包、远程认证或真机外部 MCP 已通过。
