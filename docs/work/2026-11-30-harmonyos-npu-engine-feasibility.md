# 鸿蒙手机 NPU 推理引擎可行性

2026-11-30。Mate 60 的通用 HiAI/NNRt 路线已通过一次禁止 CPU 回退的真机图执行。9020 上 Qwen2.5‑1.5B 已有作者的生成日志，9000S 上的本机 LLM 仍缺目标图和真机生成证据。独立项目适合承担芯片适配、模型制品和推理运行时接口，Mobile Harness 继续承担工具执行和会话编排。 [Mate 60 真机证据](../evidence/device-lab/20261130-mate60-npu-capability.json) · [9020 作者实测](https://github.com/Yaphet-Chen/kirin9020-qwen25-1b5-llm-demo/blob/cf7e208dfbfa8006f9d98ade83c212c3241c846f/06_demo_harmony_next_app/README.md#L90-L94)

## Mate 60 实测

USB 连接的 BRA‑AL00 运行 HarmonyOS 7.0.0.111、API 26。使用普通调试签名 HAP，从 ArkTS 检查系统能力，从同一应用进程的 N-API 查询 HiAI 和 NNRt。HiAI 版本为 `106.636.120.010`，唯一列出的设备是 `HIAI_F`（`OH_NN_ACCELERATOR`）。`canIUse('SystemCapability.AI.HiAIFoundation')` 返回 `true`，`SystemCapability.AI.CANN.LLMEngine` 返回 `false`。系统公共 LLM 入口和底层执行图属于不同的系统能力。 [华为能力检测](https://developer.huawei.com/consumer/cn/doc/HarmonyOS-Guides/cannkit-issupported/) · [公开 LLM API](https://developer.huawei.com/consumer/cn/doc/harmonyos-references/cannkit-llm-engine/) · [原始结果](../evidence/device-lab/20261130-mate60-npu-capability.json)

华为 CANN 示例的 2,496,459 字节 SqueezeNet `hiai.om` 兼容性检查通过。编译显式绑定 `HIAI_F`、设备顺序只配置 NPU，设置并读回 `HIAI_FALLBACK_DISABLED`。分别输入全零和确定性浮点数组，`OH_NNExecutor_RunSync` 均返回 0，返回的两块 4,000 字节输出有不同指纹。此次运行耗时 2.727 ms 和 1.706 ms，仅对应这一分类模型和这两次调用。临时 HAP 退出后已恢复原测试 HAP，真机 LLM 尚未加载。 [官方模型](https://gitcode.com/HarmonyOS_Samples/cannkit-samplecode-clientdemo-cpp/blob/a574ed3c2a8b5eca81eadb7a2e8f66e5d2bbd257/entry/src/main/resources/rawfile/hiai.om) · [回退控制 API](https://developer.huawei.com/consumer/en/doc/harmonyos-references/cannkit/) · [真机证据](../evidence/device-lab/20261130-mate60-npu-capability.json)

## 克隆和源码核对

以下八个仓库保存在本机 Mobile Harness 的 `.build/research/harmonyos-npu-20261130/`。本次克隆保留源码和仓库跟踪的依赖，关闭 Git LFS smudge，未运行来源仓库的构建或部署脚本。

| 仓库与固定版本 | 适合复用的经验或证据 |
| --- | --- |
| [Yaphet-Chen/kirin9020-qwen25-1b5-llm-demo · cf7e208](https://github.com/Yaphet-Chen/kirin9020-qwen25-1b5-llm-demo/tree/cf7e208dfbfa8006f9d98ade83c212c3241c846f) | 完整的 Qwen2.5‑1.5B 量化、ONNX、OMC、签名 HAP 与端云对比配方。作者报告 9020 的 base 为 27.3 ms/token，Instruct 为 30.2 ms/token。 |
| [HarmonyOS_Samples/cannkit_samplecode_lm_engine_cpp · 762941b](https://gitcode.com/HarmonyOS_Samples/cannkit_samplecode_lm_engine_cpp/tree/762941b62cc8273486a482fe15576de95df0e5f8) | Yaphet-Chen 所用的华为样例基线，含导出工程和 HarmonyOS NEXT App 骨架，调用 DDK 的 `libhiai_llm_engine.so`。 |
| [nowang6/kirin-npu-llm · 8283f80](https://github.com/nowang6/kirin-npu-llm/tree/8283f8062bf6bb47bf71471b91c2c0918721d88d) | 原生 CLI、拆分 prefill/decode 统计、批处理及工具调用评测。转换默认 YAML 只有 1 层，README 配方和执行器为 28 层，量化 YAML 与 README 的目标芯片也需统一。README 的 34.8 tok/s 属输出示例。 |
| [nowang6/kirin_npu_llm_app · 5c5d8ba](https://github.com/nowang6/kirin_npu_llm_app/tree/5c5d8ba2add1c0cf923a78a2c8abb1b993615e3d) | 原生 ArkTS/N-API App，与 CLI 中的旧 HiAI LLM Engine 二进制 SHA-256 相同，适合查看流式回调和模型路径。 |
| [nowang6/kirin-npu-quant · 4b26a63](https://github.com/nowang6/kirin-npu-quant/tree/4b26a6378a35bb7d156f85bbec97d9d3a4de78ba) | dopt 校准、量化仿真和多个 Qwen OMC 配方，包含 9020 与 X90 的不同配置。 |
| [nowang6/kirin_npu_llm · 561c061](https://github.com/nowang6/kirin_npu_llm/tree/561c061e53c53c48d72ec44fa70db13c474edb54) | 早期的 Qwen2.5 导出和 9020 OMC 配方。 |
| [nowang6/kirin_npu_qwen25 · d6f079e](https://github.com/nowang6/kirin_npu_qwen25/tree/d6f079eac16b4b08cb1bce70b8e777c1f93f0011) | Qwen2.5‑0.5B 的 FP16 ONNX 与 KV 实验。 |
| [nowang6/kirin_npu_qwen3 · 5278e38](https://github.com/nowang6/kirin_npu_qwen3/tree/5278e38fded02bae924adbce225d81a402f3c14e) | Qwen3‑0.6B 导出和主机测试，旧 README 的芯片参数是占位符。 |

Yaphet-Chen 的 Instruct 实验采用 group 64 的 INT4 权重量化、64 token 的 prefill 档位、单 token decode 和 2,048 token KV。制品包括约 3.7 MB 的 OMC、约 1.35 GB 的外置权重，以及分词器、embedding 和运行配置。它调用打包进入 HAP 的旧 `LLMEngine_*` ABI，源码和报告没有逐算子硬件 profile。仓库提供配方和结果，未提供可直接克隆的 OMC 权重。复现依赖 Linux 导出环境、对应的 9020 CANN DDK 插件以及该版本的引擎库。 [复现手册](https://github.com/Yaphet-Chen/kirin9020-qwen25-1b5-llm-demo/blob/cf7e208dfbfa8006f9d98ade83c212c3241c846f/REPRODUCE.md) · [量化与运行配置](https://github.com/Yaphet-Chen/kirin9020-qwen25-1b5-llm-demo/blob/cf7e208dfbfa8006f9d98ade83c212c3241c846f/QUANTIZATION.md)

nowang6 的 CLI 和 HAP 外层没有独立 CPU 解码器。旧库内部的算子分派仍需真机记录。最新转换仓的单层配置和 X90 量化参数与 9020 示例不同，直接复现需统一。七个 GitHub 仓库的固定树都缺仓库级许可证文件，nowang6 所带 HiAI 二进制也未找到再分发声明。拟议项目用公开接口、明确许可的依赖和自行生成的制品。 [CLI 链接](https://github.com/nowang6/kirin-npu-llm/blob/8283f8062bf6bb47bf71471b91c2c0918721d88d/engine_ohos/CMakeLists.txt#L11-L38) · [单层配置](https://github.com/nowang6/kirin-npu-llm/blob/8283f8062bf6bb47bf71471b91c2c0918721d88d/model-converter/model_info_target.yaml#L39-L46) · [量化配置](https://github.com/nowang6/kirin-npu-llm/blob/8283f8062bf6bb47bf71471b91c2c0918721d88d/model-converter/optimize-config.yaml#L31-L37)

## 独立项目边界

1. **运行时。** 做有明确芯片和模型兼容声明的鸿蒙 NPU 运行库。先接公开 HiAI/NNRt，用 MindSpore Lite `lite_llm` 的模型装载和 KV 管理做参考。公开设备选择要能确认目标加速器。声明 NPU 推理时，整段语言模型前向禁止静默回退，失败返回可定位的原因。N-API 提供模型装载、流式生成、取消、计数和分阶段耗时。模型包记录目标芯片、运行时版本、上下文档位和制品哈希。 [NNRt 公开接口](https://developer.huawei.com/consumer/cn/doc/HarmonyOS-references/capi-neural-network-core-h/) · [Lite LLM API](https://github.com/mindspore-ai/mindspore-lite/blob/master/mindspore-lite/lite_llm/docs/LLM-API.md)
2. **9000S 与 9020。** 单独用 9020 的已知模型配方复验语言生成。Mate 60 的下一关是找到或生成它能加载的完整小模型图，并验 prefill 和 decode。华为公开文档说明 OMC 产物绑定目标平台，当前列举 9020、9030、X90。需要给 9000S 找到独立的编译目标、可兼容图或经验证的在线构图路径。通用 NPU 证据已成立，完整语言图仍待验证。 [官方 OMC 转换](https://developer.huawei.com/consumer/cn/doc/harmonyos-guides/cannkit-model-conversion-example/) · [Lite LLM 真机矩阵](https://github.com/mindspore-ai/mindspore-lite/blob/master/mindspore-lite/lite_llm/tests/st/README.md)
3. **Mobile Harness。** 保持 DSH 使用现有本地 provider 接口。引擎负责模型加载和生成，DSH 执行 GitHub issue、日志读取和结果回填。2,048 token 的 9020 Demo 用例只作为短上下文基线，标准 DSH 此前在模拟器测得单次 9,548 token 输入。工具任务和长上下文应各自实测。 [实验分支基线](2026-11-28-local-inference-settings.md)

华为 CANN 社区的 `cann-local-lm` 已有独立转换器、KV 管理和流式运行时，当前公开主矩阵为 Gemma 4 / X90。另建项目的价值在于普通手机 HAP 的设备支持、可复验制品和推理 SDK 层。第一阶段复用已有计算后端，以签名 HAP 的语言模型真机结果判断后续投入。 [CANN 开源引擎](https://gitcode.com/cann/cann-local-lm) · [版本矩阵](https://raw.gitcode.com/cann/cann-local-lm/raw/master/docs/zh/version_evolution.md)
