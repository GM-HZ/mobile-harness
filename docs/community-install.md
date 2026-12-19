# DSH MH 社区自用版安装

适用于 HarmonyOS ARM64 手机和自己的调试设备。下载与手机兼容的版本，预留安装及首次解包空间。首次安装需要电脑、USB 调试授权和自己的华为调试签名。请只用可信源码和发行页的文件。项目不接收账号、口令、设备标识、证书或私钥。

## 选一种方式

- 想直接用应用，下载 `dsh-mh-harmonyos-self-arm64-v0.6.0.zip`，无需下载源码或构建输入。先用可信发布页单独核对 ZIP 的 SHA-256，再解压。解压后包含未签名 HAP、摘要、安装助手、本说明和来源提交。
- 已经有自己的签名工具，先按下文校验 HAP，在本机用本人签名材料签名。保留原包名、权限及所有原生库。不接受删除权限、卸载旧版或更换包名来修复安装失败。
- 想自行编译，使用相同版本源码和单独的构建输入包，见末节。

普通 self 的包名是 `org.sayact.nodepoc`。保留工作区命令、文件、插件和 MCP，LSP 与 Office 转换资源按需下载。第三方插件能操作应用可访问的数据，只安装可信来源。没有随包的本地推理模型。请勿将个人签名后的 HAP 或签名目录转发给其他人。

## 用 HapSign 图形界面安装

[HapSign](https://github.com/guantw/HapSign) 是第三方桌面签名工具，可直接处理上面解压出的 `dsh-mh-harmonyos-self-arm64-v0.6.0-unsigned.hap`。工具负责签名和安装，DSH MH 的编译已完成。无需再下载构建输入包。

1. 在 [HapSign v0.3.0 发布页](https://github.com/guantw/HapSign/releases/tag/v0.3.0) 选用下表的原始归档。若本地合集中已有匹配的归档，直接用发布页的 `SHA256SUMS` 核对后完整解压。HapSign 与 DSH MH 分别核对摘要。
2. 先保存手机上的工作。开启开发者模式和 USB 调试，仅连接目标手机，解锁并确认调试授权。
3. 启动 HapSign，拖入解压出的未签名 HAP，点击「查看权限」和「检测设备」。核对包名 `org.sayact.nodepoc`、版本 `0.6.0`、构建号 `139` 和目标设备。
4. 点击「签名并安装」。首次使用按提示在本人浏览器完成华为开发者账号授权。升级时沿用之前的签名身份。若提示身份冲突、权限不足或需要卸载，停止操作，先保留原应用和数据。

| 电脑平台 | 上游归档 | 启动入口 |
| --- | --- | --- |
| macOS Apple 芯片 | [macos-arm64.zip](https://github.com/guantw/HapSign/releases/download/v0.3.0/HapSign-v0.3.0-macos-arm64.zip) | `HapSign.app` |
| Windows x64 | [windows-x64.zip](https://github.com/guantw/HapSign/releases/download/v0.3.0/HapSign-v0.3.0-windows-x64.zip) | `HapSign/HapSign.exe` |
| Linux x64 | [linux-x64.tar.gz](https://github.com/guantw/HapSign/releases/download/v0.3.0/HapSign-v0.3.0-linux-x64.tar.gz) | `HapSign/bin/HapSign` |

**使用前请确认信任来源。** 上游说明这些桌面程序未做发布者签名或公证。[该版本的说明](https://github.com/guantw/HapSign/blob/v0.3.0/README.md)记载 Windows 使用当前用户 DPAPI，macOS 和 Linux 以仅当前用户可读写的明文文件保存登录令牌。不要共享缓存或授权目录。若系统阻止运行、需要避免第三方登录或签名失败，可使用下文的 DevEco SDK 路径。此处记录的是上游操作方法，尚未用个人账号验证 HapSign 对本版本的完整签装流程。

## 用 DevEco SDK 校验和安装

使用 Python 3.9 以上。在解压目录运行以下命令。校验本地文件不需要连手机，不会发起网络请求。随包摘要能检查文件损坏，不能独立证明来源。

```sh
python3 community_hap.py dsh-mh-harmonyos-self-arm64-v0.6.0-unsigned.hap
```

验签和安装使用 DevEco Studio SDK 26 的 Java、hap-sign-tool 和 hdc。macOS 默认安装目录为 `/Applications/DevEco-Studio.app/Contents`。其他路径请将 `DEVECO_HOME` 指向含 `jbr` 和 `sdk` 的目录。Windows 和 Linux 的实际签名安装未验收。

**已有个人签名包**，可以先不接手机，使用 `--signed` 指向由同一未签名 HAP 签出的文件。安装助手会用 SDK 验签，检查调试 Profile 的包名和有效期，并逐项比较原文件和签名包内容。单独重新构建的 HAP 即使版本号相同，内容也可能不同。

```sh
python3 community_hap.py dsh-mh-harmonyos-self-arm64-v0.6.0-unsigned.hap --signed /path/to/personal.hap
```

**使用自己的手动调试材料**，按[华为签名说明](https://developer.huawei.com/consumer/cn/doc/harmonyos-guides/ide-hmos-signing/)准备与包名、设备和密钥匹配的文件。在电脑私有目录各放一个 .cer、.p12 和 .p7b，指定实际密钥别名。助手使用 ECDSA，SDK 在交互终端询问口令。请勿把口令写在命令里。无需向脚本填写 DevEco 自动签名配置中的加密字段。

```sh
python3 community_hap.py dsh-mh-harmonyos-self-arm64-v0.6.0-unsigned.hap --keys "$HOME/dsh-keys" --alias myKey --out "$HOME/dsh-keys/personal-139.hap"
```

**要安装时**，先保存编辑和正在进行的会话。开启手机开发者模式和 USB 调试，连接电脑并确认调试授权，只连接一台 USB 真机。在上述 `--signed` 或首次 `--keys` 命令末尾追加 `--install`。安装会中断运行中的应用。助手只请求 `hdc install -r`，不会卸载或清数据，成功后会核对已安装版本。已有签名输出时请使用 `--signed`，不会覆盖之前的文件。

## 更新或安装失败

后续版本沿用原密钥、包名和应用身份，备份密钥并关注调试证书和 Profile 的有效期。自动签名未关联注册应用时，应用标识可能变化。遇到签名不匹配、版本回退、设备未授权或系统不兼容，保留旧应用，核对材料和版本。卸载可能丢失会话与工作区。不要用其他人的签名包覆盖自己的版本。参考[华为证书说明](https://developer.huawei.com/consumer/cn/doc/app/agc-help-cert-faq-0000002329508280/)和[安装错误码](https://developer.huawei.com/consumer/cn/doc/harmonyOS-guides/bm-tool/)。

## 从源码构建

检出 SOURCE.txt 对应提交。在 ARM64 macOS 上准备 DevEco Studio SDK 26、Node.js 24.24.0 和仓库构建指南要求的工具。先核对同版本 `dsh-mh-build-inputs-v0.6.0.zip` 的发布摘要，再解压至空目录。下列示例假定在仓库根目录，输入包保存在上级目录。首次构建还需要联网获取锁定依赖。

```sh
git submodule update --init --depth=1
./scripts/vendor/verify.sh
mkdir -p .build/community-inputs
unzip ../dsh-mh-build-inputs-v0.6.0.zip -d .build/community-inputs
(cd .build/community-inputs && shasum -a 256 -c ../../docs/build-inputs.sha256)
export HARMONY_INPUTS_DIR="$PWD/.build/community-inputs"
export HARMONY_BUILD_NODE="$(command -v node)"
HARMONY_SELF_BUILD=1 HARMONY_UNSIGNED=1 ./build.sh --package
```

在 `.build/artifacts/harmonyos/` 取刚生成的 unsigned HAP 与同名摘要，本机用 `scripts/build/community_hap.py` 处理。也可以在 DevEco Studio 打开 `.build/stage/harmonyos/`，按[自动签名指南](https://developer.huawei.com/consumer/cn/doc/harmonyos-guides/ide-signing-auto/)配置个人签名并运行。暂存目录会在下次构建时刷新，请将需要长期使用的签名配置保存在仓库外。
