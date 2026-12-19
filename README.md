# Mobile Harness · DSH MH

**HarmonyOS 0.6.0 社区预览版 / Community preview** · build 139 · ARM64 · API 26+

[**下载免编译包 / Download ZIP**](https://github.com/GM-HZ/mobile-harness/releases/download/v0.6.0/dsh-mh-harmonyos-self-arm64-v0.6.0.zip) · [安装指南 / Install](docs/community-install.md) · [发布说明 / Release notes](https://github.com/GM-HZ/mobile-harness/releases/tag/v0.6.0) · [官网 / Website](https://gm-hz.github.io/mobile-harness/)

DSH MH 把 DeepSeek Harness 带到鸿蒙手机。你可以让它整理附件、编辑工作区文件、运行脚本或检查 Git 改动。会话和工作区保存在手机上，模型服务由你在应用内配置。

DSH MH runs DeepSeek Harness on HarmonyOS phones. Organize attachments, edit files, run scripts and review Git changes. Sessions and workspaces stay on the phone. Choose a model provider in the app.

## 安装到手机 / Install on your phone

**真机安装前，请为 ZIP 里的 HAP 签名。** 准备电脑、USB 数据线和已开启调试的鸿蒙手机。首次办理调试签名需要华为开发者账号。

1. 下载上方 545.4 MiB 的社区版 ZIP，核对 [SHA-256](https://github.com/GM-HZ/mobile-harness/releases/download/v0.6.0/SHA256SUMS) 后解压。
2. 按[安装指南](docs/community-install.md)使用 DevEco SDK 和随包助手，或单独下载第三方 [HapSign](https://github.com/guantw/HapSign/releases/tag/v0.3.0)，为本人设备签名并通过 USB 安装。
3. 打开 DSH MH，连接 DeepSeek 账号或配置 API Key，选择模型后开始对话。

升级时沿用原签名身份，若提示签名冲突，请保留原应用，避免丢失数据。本版不含本地推理模型。在线模型服务可能接收任务涉及的提示词、附件和工具结果。只安装可信插件。

**Sign the HAP for your phone before installing it.** You need a computer, a USB cable and a phone with debugging enabled. Obtaining your first debug profile requires a Huawei developer account.

1. Download the 545.4 MiB ZIP above, verify its [SHA-256](https://github.com/GM-HZ/mobile-harness/releases/download/v0.6.0/SHA256SUMS) and extract it.
2. Use the DevEco SDK and included helper or the optional third-party [HapSign](https://github.com/guantw/HapSign/releases/tag/v0.3.0) tool to sign the HAP and install over USB.
3. Open DSH MH, connect a DeepSeek account or configure an API key, then select a model.

Keep your signing identity for upgrades. Uninstalling to resolve a conflict can erase your data. This build includes no local inference model. Online providers may receive prompts, attachments and tool results. Install only plugins you trust.

## 产品能力 / Capabilities

| 能力 / Capability | 中文 | English |
| --- | --- | --- |
| 会话与工作区 / Sessions and workspaces | 在应用内继续已有会话，读取、搜索和编辑工作区文件。工具调用沿用 DSH 的权限和审批流程。 | Resume a session in the app and read, search, or edit workspace files. Tool calls follow DSH permissions and approvals. |
| 命令与代码 / Commands and code | 社区版通过 Alpine / PRoot 运行 Bash、Git、Python、Node.js 和 pnpm，支持程序化工具调用（PTC）。 | The community build runs Bash, Git, Python, Node.js and pnpm through Alpine / PRoot and supports programmatic tool calling (PTC). |
| 扩展与协作 / Extensions | 使用 Skills、Workflow、插件和 MCP。0.6.0 修复了 dshmarket 识别包管理器、加载目录和检查更新的问题。Forge 支持授权后的 GitHub 操作。 | Use Skills, Workflow, plugins and MCP. Version 0.6.0 fixes package manager detection, catalog loading and update checks in dshmarket. Forge supports authorized GitHub actions. |
| 代码导航与文档 / Code navigation and documents | self 按需下载 LSP 和 Office 转换组件。Mate 60 已验证 Python、TypeScript 定义跳转和 DOCX 转 PDF。 | The self build downloads LSP and Office components on demand. Python and TypeScript definition lookup and DOCX-to-PDF conversion were tested on a Mate 60. |
| 恢复与后台 / Recovery and background tasks | 启动故障可进入安全模式并回滚插件配置。后台长时任务默认关闭，开启后仍受系统调度限制。 | Safe mode lets you roll back plugin settings. Background tasks are opt-in and remain subject to HarmonyOS scheduling. |

LiveShare 已完成模拟器跨设备浏览验证，真机和官方公网中继仍待验证。远程 HTTPS 直连仅在 self 和 lab 中试验。暂不支持交互式终端（PTY）。

LiveShare browser viewing across devices passed emulator testing. Physical-device testing and the official public relay are pending. Direct HTTPS connections are experimental in self and lab builds. Interactive PTYs are unsupported.

[查看逐项状态与证据 / See capability status and evidence](docs/architecture/feature-roadmap.md)

## 版本与构建变体 / Release status and build variants

本次 GitHub 发布提供未签名的 **self** HAP。AppGallery 版尚未上架。

This release ships an unsigned **self** HAP. The AppGallery build is still under development.

| 变体 / Variant | 中文 | English |
| --- | --- | --- |
| 普通包 / Standard (`store`) | 常规本机使用，包含随包命令行工具。 | Standard on-device build with bundled command-line tools. |
| 自建包 / Self (`self`) | 面向本地自建，启用额外执行工具和随包签名库。 | Self-built variant with additional execution tools and signed libraries. |
| 实验包 / Lab (`lab`) | 用于设备实验和回归验证。 | Variant for device experiments and regression testing. |
| AppGallery 候选 / AppGallery candidate (`appgallery`) | 从同一源码生成的独立原生候选包，包含独立包名、隐私同意界面和原生图片处理、工作区搜索。 | Separate native release candidate from the same source, with its own bundle ID, privacy consent screen, native image handling, and workspace search. |

[第一可用版本计划 / First usable release plan](docs/work/2026-11-21-first-usable-version.md) · [发布手册 / Release runbook](docs/architecture/release-runbook.md)

## 本地构建 / Build locally

仅自行编译时需要[构建输入包 / Build inputs](https://github.com/GM-HZ/mobile-harness/releases/download/v0.6.0/dsh-mh-build-inputs-v0.6.0.zip)（320.2 MiB）。按[源码构建步骤](docs/community-install.md#从源码构建)检出 `v0.6.0`、初始化子模块并校验 142 项输入。已验证环境为 Apple 芯片 Mac、DevEco SDK 26 和 Node.js 24.24.0。

For a source build, check out `v0.6.0` and follow the [build instructions](docs/community-install.md#从源码构建) to initialize submodules and verify the 142 inputs. The tested environment was Apple silicon macOS with DevEco SDK 26 and Node.js 24.24.0.

[运行时版本 / Runtime versions](versions.lock.json) · DeepSeek Harness `0.3.0-rc.1` · Host Node.js `24.24.0` · Alpine Node.js `24.14.1`

DevEco 源工程位于 `apps/harmonyos/`，构建在 `.build/stage/` 生成可打开的 DevEco 工程。`packages/dsh-host/` 和 `packages/bundles/` 持有 DSH 装配，`runtime/harmonyos/` 持有平台代码，`vendor/repos/` 记录上游子模块。

The DevEco source project lives in `apps/harmonyos/`. The build generates a DevEco project under `.build/stage/`. DSH assembly is in `packages/dsh-host/` and `packages/bundles/`, platform code is in `runtime/harmonyos/`, and upstream submodules are in `vendor/repos/`.

[完整构建与验证指南 / Full build and validation guide](docs/development.md)

## 交付与证据 / Delivery and evidence

Mate 60 使用 DevEco SDK 调试签名和随包助手，从 build 137 覆盖升级到 139，保留了 484 个原有会话和工作区。七项真机回归均通过，含重试。HapSign 的首次授权与签装流程尚未实测。

A Mate 60 upgraded from build 137 to 139 using a DevEco SDK debug signature and the included helper. All 484 existing sessions and the workspace were preserved. All seven device checks passed with retries. First-time authorization and installation via HapSign remain unverified.

[0.6.0 验收报告 / Validation report](docs/work/2026-12-18-060-community-distribution.md) · [主线复测与重试 / Checks and retries](docs/evidence/device-lab/20261219-060-main-recheck.json) · [构建校验 / Build checks](docs/evidence/release/0.6.0-4ee904fb11d57b19d88100656d1c9f3fa9fa9b35.json)

## 文档 / Documentation

| 内容 / Topic | 入口 / Link |
| --- | --- |
| 为什么从手机出发 / Why start with the phone | [项目愿景 / Vision](docs/vision.md) |
| 鸿蒙、云端、远端控制、Android 的阶段目标 / Milestones for HarmonyOS, cloud, remote control, and Android | [路线图 / Roadmap](docs/roadmap.md) |
| 当前运行方式与跨设备设计 / Runtime and cross-device design | [架构 / Architecture](docs/architecture.md) |
| 鸿蒙调研与历史原件 / HarmonyOS research and historical material | [研究索引 / Research index](docs/research/harmonyos-runtime.md) |
| 签名包、实测范围及失败记录 / Signed packages, test coverage, and failures | [版本记录 / Release history](docs/releases.md) · [回归矩阵 / Validation matrix](docs/workspace-validation.md) · [证据目录 / Evidence](docs/evidence/) |
| GitHub Pages 静态官网 / Static GitHub Pages site | [官网源码 / Website source](site/) · [官网开发与发布 / Website development and publishing](docs/product-website.md) |

## 开发规则 / Contributor guidelines

从根 `AGENTS.md` 出发，按改动范围查阅模块规则和相关合同。适配、补丁和功能改动须通过对应门禁，并留下可追溯的验证证据。

Start with the root `AGENTS.md` and follow the module rules and contracts relevant to your change. Adaptations, patches, and feature changes require the applicable gate to pass and traceable validation evidence.

[开发规则 / AGENTS.md](AGENTS.md) · [框架规则 / Framework](docs/architecture/framework.md) · [能力矩阵 / Capability matrix](docs/architecture/feature-roadmap.md) · [门禁系统 / Quality gates](gates/README.md)
