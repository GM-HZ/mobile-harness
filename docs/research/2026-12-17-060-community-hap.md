# 0.6.0 · 鸿蒙手机社区自助构建、签名与安装

北京时间 2026-12-17 至 12-18 核对。范围为个人用本人账号和签名材料，在自有 HarmonyOS 手机上开发调试。依据华为文档、社区公开源码与本仓库历史记录。本次调研未登录开发者中心或运行第三方社区签名工具。项目实现与验证范围见[自助安装说明](../community-install.md)和本轮验收记录。

## 自助安装路径

社区可以提供源码和可核验的 unsigned self HAP。使用者可以用匹配的 DevEco SDK 从源码构建，也可以核对预构建包的摘要后，用 SDK 中的 `hap-sign-tool.jar sign-app` 在电脑上签名。华为明确示范了给既有 unsigned HAP 单独签名，再通过 hdc 安装到华为真机。签名后的 HAP 适用于调试 Profile 授权的设备。这里的“自签”指用本人密钥和华为签发的调试材料在本地签名。社区无需收集账号密码、私钥或设备 UDID。 [华为命令行流水线](https://developer.huawei.com/consumer/cn/doc/harmonyos-guides/ide-command-line-building-app/) · [华为调试证书 FAQ](https://developer.huawei.com/consumer/cn/doc/app/agc-help-cert-faq-0000002329508280/)

| 环节 | 要求及可自动化范围 |
| --- | --- |
| 从源码构建 | 官方命令行工具支持 Windows、macOS、Linux，包含 ohpm 与 Hvigor。Mobile Harness 当前构建脚本默认使用 macOS DevEco 安装布局，其他系统的项目级支持待证实。ohpm 负责解析依赖。官方中心仓的发布格式为 HAR 或 HSP 产出的 tgz，文档所列 300 MB 上限适用于这些库包。 [华为流水线](https://developer.huawei.com/consumer/cn/doc/doccenter-deveco-studio/ide-command-line-building-app/) · [ohpm publish](https://developer.huawei.com/consumer/cn/doc/harmonyOS-guides/ide-hmos-ohpm-publish/) · [项目构建脚本](../../scripts/build/harmonyos.sh) |
| 首次签名 | DevEco 自动签名需登录本人华为开发者账号，连接真机或使用已登记设备。手动路径在本地生成 `.p12` 与 `.csr`，在本人 HarmonyOS 开发者中心申请调试证书 `.cer`，登记设备 UDID，并为工程包名申请匹配证书与设备的调试 `.p7b`。拿到材料后可用 Hvigor 或 SDK 签名工具完成本地签名。华为提供个人开发者实名认证。 [DevEco 自动签名](https://developer.huawei.com/consumer/cn/doc/harmonyos-guides/ide-signing-auto/) · [调试 Profile](https://developer.huawei.com/consumer/cn/doc/App/agc-help-debug-profile-0000002248181278/) · [手动签名材料](https://developer.huawei.com/consumer/cn/doc/harmonyos-guides/ide-hmos-signing/) · [个人开发者认证](https://developer.huawei.com/consumer/cn/doc/App/hdc-verification-introduction-0000002752607793/) |
| 安装 | 真机开启开发者模式。USB 路径还要开启 USB 调试并授权连接，DevEco 也支持无线调试。电脑用官方 hdc 安装已签名 HAP，可在多目标时指定设备。升级时 `hdc install -r` 请求覆盖安装，系统仍进行签名、Profile 和版本校验。 [华为真机安装 FAQ](https://developer.huawei.com/consumer/cn/doc/harmonyOS-faqs/app-debugging-faq-0005/) · [hdc 文档](https://developer.huawei.com/consumer/cn/doc/harmonyOS-guides/hdc/) · [bm 安装错误](https://developer.huawei.com/consumer/cn/doc/harmonyOS-guides/bm-tool/) |
| 有效期 | 华为应用证书 FAQ 给出实名账号调试证书有效期为 1 年，未实名为 14 天。证书不可续期，到期也会使关联 Profile 失效，已安装应用可能提示过期或被阻止启动。需换证、重建 Profile 并重新签包，实际到期时间以签发材料为准。未证实本项目 Profile 的独立有效期。 [华为证书 FAQ](https://developer.huawei.com/consumer/cn/doc/app/agc-help-cert-faq-0000002329508280/) |
| 构建模式与签名类型 | Hvigor 的 `buildMode=release` 指编译模式，工程可以据此构建 unsigned HAP。最终调试或发布身份由签名材料决定。华为将仅用 OpenHarmony 签名安装到 HarmonyOS 真机列为签名故障。常规发布证书与发布 Profile 面向提审发布，华为 bm 对用发布 Profile 做调试列出 `9568322`。仓库既有“release self”分发门禁核对发布签名条件，个人调试候选需按自助安装路径留证。 [华为构建模式](https://developer.huawei.com/consumer/cn/doc/HarmonyOS-Guides/ide-hvigor-compilation-options-customizing-guide/) · [真机调试签名故障](https://developer.huawei.com/consumer/cn/doc/harmonyos-faqs-V2/faq-debugging-and-running-0000001166752005-V2) · [bm 安装错误](https://developer.huawei.com/consumer/cn/doc/harmonyOS-guides/bm-tool/) · [项目发布手册](../architecture/release-runbook.md#local-release-haps) |

## 更新、换签和数据

- 华为 bm 对同包名覆盖安装的签名规则是签名密钥或 APP ID 至少一项一致。两项都变时会报 `9568332`，先卸载但保留数据也会触发同一校验。调试与发布的 Profile 类型不一致另有校验。 [bm 安装错误](https://developer.huawei.com/consumer/cn/doc/harmonyOS-guides/bm-tool/)
- 长期自助使用可固定个人 AGC 应用与包名，保管首次使用的密钥。华为说明，通过同一 AGC 应用手动申请 Profile 得到的 `appIdentifier` 来自在 AGC 创建应用时生成的 APP ID，会跨版本、更换证书和更换公私钥保持不变。DevEco 的关联注册应用自动签名也可固定应用身份，未关联模式每次重新生成 `appIdentifier`。首次个人签名能否覆盖现有发行方签名，以及换证后 DSH 账号、会话、引导和工作区是否保留，仍需用隔离数据真机验证。 [华为应用标识 FAQ](https://developer.huawei.com/consumer/cn/doc/harmonyos-Guides/common-problem-of-application/) · [DevEco 自动签名分类](https://developer.huawei.com/consumer/cn/doc/harmonyos-guides/ide-signing-auto/)
- 历史普通 self 的包名为 `org.sayact.nodepoc`，AppGallery 使用 `org.mobileharness.dshmh`，各自持有应用数据。如果签名或 Profile 类型冲突，安装流程应保留旧应用并报告冲突。用隔离环境验证迁移或独立包名，再确认现有用户的迁移方案。 [历史分发调研](2026-12-14-0522-distribution.md#对-dsh-mh-的具体影响) · [bm 安装错误](https://developer.huawei.com/consumer/cn/doc/harmonyOS-guides/bm-tool/)

## 社区项目的实际证据

| 项目 | 已核实的代码和边界 |
| --- | --- |
| HiSH | MIT 手机、平板和电脑端 Linux Shell，包含 QEMU 与随包的 User mode Linux 引擎。作者同时提供 Releases 下载后自行签名和从源码构建两条路径，源码有独立 Phone 模块的构建说明。核到一个标注 41 MB 的 release ZIP，未下载查看内容。 [项目说明及构建入口](https://github.com/harmoninux/HiSH#如何获取) · [具体发布资产](https://github.com/harmoninux/HiSH/releases/expanded_assets/release-20260516) |
| HiUM、harmonyos-ci | HiUM 的 Makefile 交叉编译 QEMU 依赖，用 Hvigor 签名并产出 HAP，经 hdc 部署，本地签名配置留在 `.ohos/`。harmonyos-ci 的公开工作流剥离本机签名配置、装 ohpm 依赖并构建 unsigned HAP。仓库报告的端到端样包为 112,803 字节。两者分别提供原生依赖本地打包与无私钥 CI 出包的参考。 [HiUM Makefile](https://github.com/harmoninux/HiUM/blob/master/Makefile) · [harmonyos-ci 工作流](https://github.com/DaLongZhuaZi/harmonyos-ci/blob/main/.github/workflows/build.yml) · [样包说明](https://github.com/DaLongZhuaZi/harmonyos-ci/blob/main/README.md) |
| HapSign | [项目说明](https://github.com/guantw/HapSign)提供桌面自动调试签名与安装。作者要求实名华为开发者账号和设备调试授权，工具需要参与账号授权并依赖在线接口。这个流程接近免编译安装。未使用个人凭据测试该工具，未随本项目分发。 |
| Auto-Installer／小白调试助手 | 作者称工具基于 hdc，支持无线安装及更换自定义证书。公开仓库仅含 README 和图片。实现、凭据处理、失败恢复和大包能力均无法从该仓库审核。 [作者仓库](https://github.com/likuai2010/auto-installer) |
| HapViewer | Apache-2.0 跨平台 HAP 查看器。作者列出对 Stage API 9+ 的读取，以及通过已配置的 hdc 安装和卸载。公开功能说明没有签名或证书申请流程。 [作者仓库和使用说明](https://github.com/westinyang/hap-viewer#使用说明) |
| LMV475/hap-installer | Apache-2.0 手机端应用。源码有 OpenHarmony 签名与 hdc 的原生封装，可导入自有签名材料，通过无线调试安装。公开 AGC 实现是空壳，无法自动申请实际证书和 Profile。签名入口设有单次 60 秒看门狗，并将包含用户密钥库口令的完整签名命令写入 hilog 和应用日志。当前公开实现不适合使用真实签名材料，也无与本项目 self HAP 相近的体积和原生库实测。 [签名封装](https://github.com/LMV475/hap-installer/blob/main/entry/src/main/ets/common/SignService.ets) · [安装入口](https://github.com/LMV475/hap-installer/blob/main/entry/src/main/ets/pages/Home.ets#L1461-L1507) · [AGC 空壳](https://github.com/LMV475/hap-installer/blob/main/entry/src/main/ets/common/AgcService.ets) · [签名参数](https://github.com/LMV475/hap-installer/blob/main/entry/src/main/ets/pages/Home.ets#L1104-L1112) · [签名重试](https://github.com/LMV475/hap-installer/blob/main/entry/src/main/ets/pages/Home.ets#L1298-L1318) · [日志写入](https://github.com/LMV475/hap-installer/blob/main/entry/src/main/ets/pages/Home.ets#L98-L110) |

## 对本仓库的验收含义

0.5.22 build 138 的签名 self HAP 为 577,132,355 字节，约 550.4 MiB。self 涉及受管命令、签名原生库和 Node 扩展 overlay。HarmonyOS 的代码签名校验覆盖执行阶段，安装成功和 `verify-app` 成功后仍要实际运行。华为公布了手机 APP 内 HAP 的 4 GB 上架限制，本次未找到对应的自助调试 HAP 容量保证。社区工具源码和上面的 41 MB 同类项目资产也没有覆盖本项目的大包签名、传输或原生加载。 [build 138 包记录](../evidence/release/0.5.22-8f04633ff0309f3b24572a5a4d3b6a8380a8c67c.json) · [能力矩阵](../architecture/feature-roadmap.md) · [华为安全白皮书第 32 页](https://consumer.huawei.com/content/dam/huawei-cbg-site/cn/mkt/privacy/privary-new/250610/down/HarmonyOS%20NEXT%E5%AE%89%E5%85%A8%E6%8A%80%E6%9C%AF%E7%99%BD%E7%9A%AE%E4%B9%A6.pdf#page=32) · [华为上架软件包限制](https://developer.huawei.com/consumer/cn/doc/app/agc-help-release-app-prepare-0000002306311921/)

建议以官方桌面工具链为第一条验收路径。保留 self 构建约束，记录预构建 unsigned HAP 和本地签名 HAP 各自的摘要、体积与 SDK 版本。比较同一 unsigned HAP 经 Hvigor 工程内签名和 SDK 单独签名后原生库条目及代码签名校验结果，再用实际准备交付的签名包跑完整真机 G3。记录签名与传输耗时、峰值内存及临时磁盘。用隔离数据先验证首次安装、同一调试身份覆盖升级、换证与签名不匹配时的数据保护。Mate 60 上的主用账号、会话和工作区按项目真机规则保护。 [self 变体](../../variants/self.json) · [现有打包路径](../architecture/release-runbook.md#local-release-haps) · [签名工具 verify-app](https://github.com/openharmony/developtools_hapsigner) · [真机门禁](../../gates/README.md#版本真机验收)
