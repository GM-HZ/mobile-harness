# 0.5.18 · 会话环境与工作区依赖

从 0.5.17 的 `a2d8397` 继续，分支 `codex/harmonyos-0.5.18-runtime-context`，源码 `c7b7afe`，DSH 0.3.0-rc.1，self build 129。保持本地推理冻结。没有推送、合并、打标签或发布。

## 模型实际拿到的内容

普通本机 Agent 通过 DSH 的 systemPrompt.context 获取环境说明。当前会话在受管工作区内、在旧目录、目录不明分别给出提示。说明区分 Host 和 Alpine，列出已验证操作、需要启用的工具与未确定项。未列出的能力可以按权限做小范围实测。实际授权和执行仍由工具决定。没有启动扫描、隐式下载、写用户配置或发送额外路径。

- G1 覆盖路径边界、旧目录、远程和非 Agent 的排除、装配后工具描述及源码语法。原来的锚点扫描把子测试日志拼进标准输出导致 JSON 解析失败，已分流，重扫得到 43 个唯一映射，缺失和歧义均为 0。
- G2 回环请求检查到一份环境说明。load_workspace_dependencies 仍返回原始路径与包版本，描述明确标注只说明已安装。对实际包检查了普通变体脚本摘要相同，AppGallery 不携带该脚本。
- G3 专项在临时工作区使用 Mate 60 当前云账号。没有在问题中给出系统、发行版或工具名。模型未调用工具，答出了鸿蒙、Alpine、office 及 document_convert，并保留了验证未列能力的可能。随后真实调用依赖清单与 Python。临时驱动首次缺少 Path 导入，在发起测试前中断，修正驱动后复用同一包。临时项目已清理。一次应答不能保证所有会话都遵循提示。

## 同一源码下的实际文件操作

| 操作 | Mate 60 | 专用模拟器 |
| --- | --- | --- |
| XlsxWriter 写入 42，校验 ZIP 并用标准库解析工作表 XML | 通过 | 通过 |
| openpyxl 读回 A1 数值 | 通过 | 通过 |
| Pillow 创建 PNG 后解码并核对像素 | 导入失败 | 通过 |
| lxml.etree 解析 XML | 导入失败 | 通过 |
| NumPy 数列求和，pandas 读取 CSV | 两者均导入失败 | 通过 |

保留 ImportError 原始分类。未将模拟器结果当成真机能力，未修改共享库权限或宣称通用原生扩展可用。0.5.17 报告记录的工作区 Node 子进程和默认隔离测试仍待解决，本版没有改变该路径。远程主机和恢复模式的排除没有做跨设备端到端实测。

## 本地交付

[本轮门禁和专项](../evidence/device-lab/20261213-0518-129-mobile.json) · [构建检查](../evidence/release/0.5.18-c7b7afefb4d4b4651bc66682ad4cb97de8a34a5a.json)

G0/G1 共 13 项及 G1 专项 5 项通过。G2 workspace-tools-session、mobile-files-session、entry-performance、extensions-session、startup-warm-budget 通过。G4 Store、self、AppGallery 本地包通过。self 包在 `.build/stable/129/self129-signed.hap`，513,795,379 字节，SHA-256 为 `5beb85354790dcbfdeba36b0d2ec35ae4298c3cea3ae6505f464959f64b86137`。仅有调试签名，正式分发签名待补。

Mate 60 保留升级核对通过，420 条既有会话、87 个工作区目录及引导状态均保留。G3 verify、exec、overlay、coding、daily、lsp、office 通过。短时后台任务回前台前完成，恢复连接 638 ms。空闲 PSS 735.7 MiB，属于单次采样。Office 转换生成 1 页、11,710 字节的 PDF，用时 6183 ms。没有验证长时间锁屏或更换设备。
