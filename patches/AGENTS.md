# 上游 npm 包补丁

## 规则

- 补丁相对 `node_modules`，可用 `-p1` 应用。每份只做一件事，便于回滚。装配时由 `harmonyos_dsh.py` 按序应用一次并核对 marker，缓存键包含补丁哈希。运行时不重复改写。
- 同步 `patches/series.json` 的 marker、removed 和 `patches/TARGETS.md`。被替换的运行时锚点登记到 `adaptation/anchors.json`，同步迁移状态。运行 `python3 scripts/adaptation/patch_targets.py` 生成 `patches/targets.json`。
- 显式跑 `python3 scripts/adaptation/patch_rehearsal.py` 验证锁定的 tarball。实际构建后用 `anchors.py` 核对装配层 marker，跑对应 G2/G3。默认 G1 只检查索引与锚点，不包含补丁排练。
