# Release runbook

Two paths produce the same release record: a local dry run and the CI tag flow.
Both end with `scripts/adaptation/release_gate.py`, which refuses to pass without
green evidence for the exact commit.

## Local dry run

```sh
./scripts/adaptation/release_dry_run.sh
```

The script uses the version in `apps/harmonyos/AppScope/app.json5`. It builds
store and self HAPs and an AppGallery Release `.app`, then validates their
shapes and sizes. The AppGallery check opens the HAP inside the `.app`.
Artifacts are copied to `.build/release-check/<version>/`. The record in
`docs/evidence/release/<version>-<commit>.json` includes each SHA-256 and the RSI
scoreboard hash. The record points to the report captured for that release in
`docs/evidence/release/rsi-<sha256>.md`. Refreshing the weekly scoreboard leaves
previous release snapshots available for verification. CI uploads the snapshots
with the release records.

The tag workflow runs the same script. The release gate requires green evidence
for the exact commit. AppGallery signing and submission use the steps in the
[AppGallery release guide](../appgallery-release.md).

## HarmonyOS 0.5 preview

The `v0.5.0` tag publishes the ordinary Store HAP for the ARM64 Phone emulator
as a GitHub prerelease. Local validation and the tag workflow both run
`./scripts/adaptation/release_dry_run.sh --store-only`. This records the
artifact hash, checks its package contents and version metadata, and requires
Store-only evidence for the tagged commit. The public assets are the unsigned
emulator HAP and its SHA-256 file. Physical-device installation uses a
provisioning profile that authorizes the device or an official distribution
channel.

## Build variants

- `store` is the regular HarmonyOS package. Its checks require the default
  build flags and prohibit the self-build loader, shim and overlay.
- `self` includes the self-build tools. `lab` uses the same source baseline and
  pins the overlay groups used in developer verification.
- `appgallery` is the native distribution package. Its HAP must contain the
  native image and search adapters and the AppGallery archive. Its package
  assertions rule out Alpine/PRoot and self-build tools.

G3 `exec` and `overlay` read the installed entry HAP's signed `selfBuild`
metadata. Self and lab packages run the original execution and overlay checks.
Store packages verify the packaged tools and the absence of self-build tools
and overlay fixtures. A missing or ambiguous flag is a setup failure.
For self and lab, a workspace copy identical to a core packaged command
(BusyBox, Bash, Node, Git or Python 3) runs the signed original with the
caller's argument vector. Matching compares the complete file contents
against fixed package bindings. The workspace filename does not select the
command. G3 checks the renamed Node and BusyBox copies with their original
exit expectations. These checks do not certify unrelated native binaries.
G3 execution checks require a complete Bash result along with the expected
output markers and per-command exits. A nonzero outer exit fails the gate.
G3 `verify` checks normal mode and authenticated HTTP 200 again after collecting
device diagnostics. A Host that becomes unhealthy after initial startup fails G3.
The extraction marker is invalidated before overwriting a layer and published
after extraction succeeds. G1 covers a rollback after partial extraction.

The emulator gates use separate application identities for the regular and
AppGallery builds. Select the actual AppGallery simulator using
`MH_APPGALLERY_EMULATOR` after installing its HAP and completing privacy consent.

```sh
python3 gates/run.py --tier G2 --only appgallery-images,appgallery-search
```

`store_build_check.py` 默认检查当前 AppScope 版本的 unsigned HAP，缺失时失败。
检查另存的产物时用 `--hap` 显式传入文件。切换 Store 和 self 会复用版本文件名，先分开保存产物。

## Plugin recovery (bad plugin)

After a normal Host boot, the app saves the `web` profile (`cordis.patch.yml`,
`cordis.yml`, `package.json`, `pnpm-lock.yaml`) to `files/plugin-snapshot/`.
A plugin crash leaves the boot marker pending. The next launch opens the
recovery page ("运行时恢复") in safe mode and preserves the snapshot.

Select **回滚插件配置并正常重开** to restore the profile and restart in normal mode.
If the snapshot is unavailable, use safe mode to remove the plugin manually.
The recovery UI test requires an unlocked screen.

## 0.5.2 性能复验

普通包保留双 Node。主 Host 使用 4 MiB 的 V8 新生代半空间，老生代继续由 V8 管理。DSH 分块和可选层使用 DEFLATE 9，PTC 运行时使用独立的解包标记。压缩变化会触发一次重新解包。检查升级后工作区、四个 PTC 文件及其标记，再单独评估已解包的进程重启。

同一台 Mate 60 上比较同签名 self 的 HAP 字节数。无活跃会话时停止应用并重启，按新主进程区分日志，取五次从 `ability foreground` 到 `ArkWeb loaded` 的中位数，同时报告回环就绪耗时和启动后第 20 秒的主进程 RSS。0.5.2 用回环页首次检测到正文替代固定等待，两个版本的页面日志不代表同一帧。连续编码任务另外记录每轮 RSS、退出码、清理结果与闲置 60 秒后的 RSS。

## Host 依赖布局与升级

从 build 85 开始，打包层把锁文件中内容相同的 DSH Zod 4.6.6 放在 `dsh/node_modules/@deepseek-ai/node_modules/zod`，保留外层 4.6.7。打包阶段过滤仅限 macOS 的调用方。G1 的 `host-regressions` 检查 ESM、CommonJS、版本分离、迁移中断和链接保护。普通包和 AppGallery 都携带来自锁文件的 `dsh-zod-owners.json`。

验收时检查核心分块和可选层中两处 Zod 根目录的版本、许可证及路径。覆盖安装后，旧独立副本会比共享版本先被 Node 发现。仅在应用自有发行目录内迁移符合条件的副本到缓存，再异步清理。中断时下次启动重试。核对启动时间线中的模块数、回环就绪和认证结果，分别测量首次解包和进程重启。用真机复验 Cloud 账号、审批、命令和编辑，专用模拟器复验插件安装、恢复和回滚。

## Verifying the candidate files

The joint dry run checks the application ID, version name and version code inside every HAP, including the single HAP in the AppGallery archive. It uses the ordinary AppScope version for the dry run. Keep the independent AppGallery ID in `HARMONY_APPGALLERY_BUNDLE` if overriding the default. Separate AppGallery submission builds may use their channel-specific version outside this rehearsal.

To recheck the exact files, pass `--artifacts-dir <directory>` to `scripts/adaptation/release_gate.py` with the matching version, commit and scope. The folder must contain the recorded filenames. The gate recomputes sizes and hashes, rejects symlinks and requires identity results for each artifact. A historical report alone cannot identify bytes currently on disk. Verify clean install on an isolated target and use a data-preserving upgrade on Mate 60.

## Local release HAPs

Ordinary builds default to debug. Run `HARMONY_HAP_BUILD_MODE=release HARMONY_SELF_BUILD=1 ./build.sh --package` for self, or set `HARMONY_SELF_BUILD=0` for Store. Release HAPs go under `.build/artifacts/harmonyos/release/{self,store}/`. Without an explicit `HARMONY_SIGNING_PROFILE` the build is unsigned. A release-mode dry run uses `HARMONY_HAP_BUILD_MODE=release ./scripts/adaptation/release_dry_run.sh` and stays unsigned.

For distribution, use the explicit local release configuration outside version control, stage all three artifacts with distinct filenames and record the **signed** self HAP with `release_evidence.py`. Run `release_gate.py --version <version> --commit <sha> --require-appgallery --artifacts-dir <dir> --require-release-self` on the same set. This opt-in check verifies the recorded hashes, self metadata, HAP and profile using the local DevEco SDK, release type, bundle, validity and device restrictions. It does not check channel approval or replace real-device installation of those signed bytes. Never archive profile contents or identifiers. A green local rehearsal alone cannot authorize distribution.

## Community self export

Use [the installation guide](../community-install.md) for personal debugging. The community archive contains the **unsigned** ordinary self build. Keep the developer's signed copy separate for G3. Do not use the AppGallery variant, a device-bound HAP, or a pre-signed HAP as the download artifact. The existing `--require-release-self` check still applies to a distributor-signed release. Passing either local check gives no permission to publish.

After preparing the matching input directory and Host build Node, run on the implementation commit with a clean tracked tree and a fresh export destination.

```sh
./scripts/adaptation/release_dry_run.sh
version=$(python3 -c 'import json; print(json.load(open("apps/harmonyos/AppScope/app.json5"))["app"]["versionName"])')
python3 scripts/adaptation/community_export.py --artifacts-dir ".build/release-check/$version" \
  --inputs-dir "$HARMONY_INPUTS_DIR" --output ".build/community/$version"
```

The export rechecks all three G4 artifacts on disk. It rejects signed candidates and packages only the self HAP, its digest, source identity, instructions and the offline helper. The separate input archive is opt-in and limited to the checked hashes in `docs/build-inputs.sha256`. On main the manual Gate Release workflow has an equivalent `community` option. This creates Actions artifacts without a GitHub Release. Review artifact visibility, redistribution rights, third-party notices, and repository access before using it. Keep private signing inputs and personal HAPs outside either archive.

For real-device acceptance, use an SDK-signed copy of the exact unsigned candidate. Compare its payload using `community_hap.py --signed`, record both hashes, and run G3 on that signed copy. Verify a same-identity upgrade without uninstalling, then check the workspace, accounts, sessions, plugin market and native extensions. Record a fresh-device install separately. A simulator, a successful SDK signature check or another build with the same version is insufficient.
