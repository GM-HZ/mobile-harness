# 鸿蒙上的 Skill、插件与 MCP

适用 DSH `0.3.0-rc.1` 的普通 Web profile。self 和普通 Store 沿用同一套插件机制。AppGallery 的[受限配置](../../../packages/bundles/mobile/appgallery.patch.yml)停用插件管理和 MCP 管理。恢复模式不启动本地 MCP。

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

## stdio 首次连接

上游 `mcpManager/probe` 默认把启动和列工具放入同一个 10 秒窗口。鸿蒙本地 stdio 冷启动实测可超过 10 秒。`mobile-mcp-budget.patch` 在未显式指定探测时限时，按服务的 `startupTimeoutMs` 设置总时限，上限 30 秒，缺失时保留 10 秒。进入列表阶段后只使用剩余时间且至多再用 10 秒，翻页不重置。显式探测时限和 HTTP 维持原状，清理仍独立计时。区分 `connect` 和 `list`，后者表示已完成协商，未必执行过 `initialize`。

`mobile-mcp-stdio.patch` 仅对有鸿蒙启动桥的 SDK 基类 stdio 自动协商生效。复用 SDK ProbeWindow 已启动的通道，新协议发现后直接列工具，存活的旧服务按原协议初始化。若发现阶段子进程已关闭且 SDK 判定走旧协议，清空读缓冲并恢复一次真正的启动。取消时禁止重启，退出通知交还会话。启动桥在创建子进程前拒绝命令时须保留原始错误，并通知会话该通道已关闭。每个连接独立，不跨配置、探测或会话共享。HTTP、固定协议、命令映射、工作区检查、环境隔离和恢复模式不变。

G1 `host-modules` 在装配层验证两代协议、提前退出和取消。G2 `extensions-session` 对能响应的 Node 和本地 npx 入口计数。真机使用真实发行的服务，验证首连、重复连接、重启后首连、工具名单和关闭，不向用户账号注入模拟数据。

G1 `compat-contracts` 验证命令映射、精确版本、越界、链接和诊断。G2 的 `extensions-session` 检查项目技能、工具回传、冷重启和停用。`extensions-market` 用专用回环索引和 npm 仓库安装组合插件，核对取消、升级、激活失败回滚和卸载后的可用工具。`extensions-discover` 覆盖 ArkWeb 的展示和取消。全部使用专用模拟器，前提见[门禁手册](../../../gates/README.md)。真机不安装夹具。G3 的 Office 与 LSP 各自验证一条真实技能和插件路径。不能据此推断任意第三方包、远程认证或真机外部 MCP 已通过。

## 插件清单与侧栏切换

进入插件页时 DSH 先用 `pluginInventory/list` 核对可管理状态，再同时请求 `pluginManager/listBundles` 和 `pluginManager/listPlugins`。三次读取使用实时配置。DSH 没有暴露替换内部查找或布局动画的扩展点，采用三份可独立撤销的包级补丁。

- `installation-plugin-meta.patch` 按需加载 [安装索引](host-startup-lsp.md#安装范围)。每次查询先核对当前解析目录，只复用实际指向安装目录的包根展示信息，返回独立副本。索引缺失、缺项、子路径或 profile 同名覆盖都走 DSH 原始查询。启用状态、运行错误、清单行和管理权限均不进入索引。
- `plugin-list-lookup.patch` 每次取清单时为实时 Loader 和配置行各建一次映射。保留首次匹配的 Loader 条目，重复配置 ID 仍不能操作，受保护项仍只读。映射不会跨请求保留。
- `drawer-motion.patch` 将抽屉滑动、遮罩渐变和收起后的隐藏延时同步缩为 140 ms，保留即时关闭和减少动态效果行为。桌面分栏不变。

升级时检查 DSH 的安装目录解析、元信息资源路径和 CSS 选择器。当上游提供等效的安装包展示索引、线性查找或可配置的移动端时长时，分别移除相应补丁。验收见[门禁手册](../../../gates/README.md#插件页响应时间)。

## 插件源预检

手机上的 `pnpm config get registry` 和 `pnpm view` 各自冷启动工作区进程。0.5.8 build 115 将插件管理器的默认单次查询预算设为 60 秒，原有显式设置优先。插件配置是整行替换，故在锁定的配置模式上调整默认值，避免覆盖用户私有源和代理。保持原有源顺序、私有源隔离、取消、安装脚本限制和回滚。查询超时与实际网络故障分别展示，不展示原始诊断内容。只有在经过 inspect 后再验证安装才能覆盖「添加插件」入口。

## 社区市场

用户安装的 `dshmarket` 和内置 `dsh-plugin-market` 分开验收。1.88.1 在普通 web 配置中默认启动 CLI，无法通过系统 PATH 发现受管 pnpm。它还单独导入依赖 WASM 的 Undici。上游没有给 web 配置分别选择包管理和 HTTP 提供方的选项。外部插件不在构建输入中，不能对其做构建期补丁。

仅普通运行模式由 Host 的加载钩子匹配 `profiles/web/node_modules/dshmarket/lib` 中的 `index.js` 与 `net.js`。前者在实际启动配置为 web 且未指定其他配置时选择上游现有 PluginManager 分支，保持真实目录、延迟获取服务和原审批。后者仅在无 WASM 时复用随包 HTTP 客户端，保留请求、代理和取消逻辑，禁止插件回收共享的 Host 调度器。模块结构不匹配时该模块原样返回。安全模式、AppGallery、其他插件和磁盘上的第三方文件均不改动。上游开放独立选项后逐项移除。

包操作写日志或读取输出失败时终止子进程并等到退出才交还原错误，防止重试与仍在写入的安装互相覆盖。不重试变更操作，不放开安装脚本。目录、更新查询、安装、启用和市场自更新是不同操作。升级社区插件后需实测目录、管理器状态、重启及后续云会话，不推断任意插件可运行。
