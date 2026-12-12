# Upstream seams

Each document here is a **contract** with upstream DeepSeek Harness (or a vendored
dependency). It records the exact files/anchors we depend on, why we depend on
them, how they fail, and which gate catches the failure. When upstream moves,
update the contract and the adaptation manifest together.

Template fields:

- **Upstream**: package + files + version pin (see `versions.lock.json`).
- **Anchor**: literal text/path/behavior we rely on.
- **Our assumption**: behavior our adapters require.
- **Failure mode**: symptom when upstream changes.
- **Replacement strategy**: extension seam to migrate to if the anchor is fragile.
- **Gate**: which gate tier fails on regression.

Current contracts:

- [host-bash-hooks.md](host-bash-hooks.md) — Bash and session persistence package patches.
- [web-settings-injection.md](web-settings-injection.md) — settings client injection.
- [native-overlay.md](native-overlay.md) — HAP native bindings and guest library/extension overlay.
- [Forge](forge-upstream-seam.md) — GitHub provider and account bridge.
- [LiveShare](liveshare-upstream-seam.md) — relay and bundle integration.
- [Speech](speech-upstream-seam.md) — SenseVoice provider.
- [AppGallery 原生 Host 接入](appgallery-native-host.md) · 受限 profile、原生图片和工作区搜索
- [Host 启动与 LSP](host-startup-lsp.md) · 安装图、静态导入和 self 语言服务交付。
- [Skill、插件与 MCP](extensions.md) · 会话工具注册、命令解析、更新和回滚。
