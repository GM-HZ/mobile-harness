# HarmonyOS compatibility layer

`runtime/harmonyos/compat/*` contains our implementations of upstream DSH
capabilities that cannot run unchanged on a phone (no native fetch shim, no
libnode, no desktop carriers, device audio/office paths). These are **feature
adapters**, not rewrites of upstream source: they are loaded by our own host
wiring (`packages/dsh-host/dsh-native-web.cjs`, subprocess env) or executed as
guest workers.

Rules:

1. Every module has a row in `adaptation/compat.json` (consumer, upstream
   capability, gate ids, decision, priority) and a section in this document.
2. `scripts/adaptation/compat_check.py` (G1 `compat-inventory`) enforces the
   inventory: no undocumented module, no dangling consumer, no unknown gate id.
3. Decision values: `keep-compat` (no upstream seam exists), `upstream-seam-candidate`
   (watch the upstream provider/bundle), `migrate-patch` (should become
   `patches/`), `converged`.
4. Migrate only when an upstream seam actually exists; otherwise keep the compat
   layer and let the gate suite guard behavior.
5. Behavior contracts: `scripts/adaptation/compat_contracts.py` (G1
   `compat-contracts`) asserts the public behavior of forge (command guard/abort),
   package (registry provenance round-trip), liveshare and sharp export surfaces;
   device-only modules stay covered by their G2/G3 feature gates.

## Modules

### dsh-boot-cache.cjs

Startup module-source cache used by `dsh-client.cjs` (`installBootCache`).
Decision: keep-compat. Gate: `capability-parity-gate`.

### fetch-shim-boot.cjs

Preloads the dshm `fetch-shim.cjs` for guest Node processes and pnpm.
Managed guest processes keep Node's memory counters when available. If reading the resident set fails because process statistics are missing or access is denied, `process.memoryUsage()` returns the three V8 counters, with `rss` and `arrayBuffers` set to `null`. The direct RSS API retains its original error. DSH has no provider hook inside a workspace Node process. Cover both cases in `compat-contracts` and `workspace-tools-session`.
Decision: keep-compat. Gates: `capability-parity-gate`, `emulator-liveshare-relay`.

### guest-stdio.cjs

Only the pinned, managed Alpine Node uses POSIX pipes for the three standard streams. The [workspace contract](seams/mobile-files.md) documents the device restriction, failure handling and retirement criteria. No IPC emulation or test isolation override.
Decision: keep-compat. Gates: `compat-contracts`, `workspace-tools-session`.

### guest-stdio-worker.cjs

Dedicated synchronous worker entry. Node preloads the stdio adapter before it loads a worker's main module. Keeping their filenames distinct prevents a module cache hit from skipping the request.
Decision: keep-compat. Gates: `compat-contracts`, `workspace-tools-session`.

### dsh-harmony-forge.cjs

Forge/GitHub runner account bridge used by the host web server. Decision:
upstream-seam-candidate (follows the upstream experimental forge bundle surface).
Gates: `emulator-forge-account`, `emulator-forge-github`.

### dsh-harmony-inspector-worker.cjs

Exposes Node internals for the inspector/debug path. Decision: keep-compat.
Gates: `emulator-inspector`, `emulator-inspector-availability`.

### dsh-harmony-liveshare.cjs

LiveShare relay/WebRTC transport adapter for the experimental LiveShare bundle.
Decision: keep-compat. Upstream config has no spawn/worker factory injection point
(see `docs/architecture/seams/liveshare-upstream-seam.md`); optional future
convergence is package-patching the client upload patches. Gates:
`emulator-liveshare-relay`, `emulator-liveshare-browser`.

### dsh-harmony-package.cjs

Package-manager (pnpm) bridge used by the plugin market/install path. Decision:
keep-compat. Gates: `emulator-plugin-market`, `emulator-plugin-public-graph`.
The web profile adapter routes the known dshmarket entry points to the existing PluginManager and no-WASM client. Check isolation and child exit on log failure with `compat-contracts`, and manager APIs with `host-contracts`.
The same module resolves local Node MCP commands within the selected working directory.
See [the extension contract](seams/extensions.md) and gates `extensions-market`, `extensions-session`.

### dsh-harmony-pnpm-fetch.cjs

Two-line preload that installs the fetch shim before pnpm runs. Decision:
keep-compat (covered by pnpm install tests). Gates: `emulator-plugin-market`,
`emulator-plugin-git-update`.

### dsh-harmony-sharp.cjs

普通版仅在原生图片绑定无法加载时使用的 sharp 适配器。 Decision:
upstream-seam-candidate. Gates: `emulator-toolkit`, `capability-parity-gate`.

### dsh-harmony-speech.cjs

Voice-input / speech launcher for the device audio path. Decision: keep-compat.
Gate: `emulator-voice-input`.

### dsh-harmony-office-worker.mjs

Office document conversion worker (paired with `packages/dsh-host/dsh-harmony-office*`).
Decision: keep-compat. Gates: `emulator-office`, `emulator-office-provider`,
`emulator-office-cancel`, `device-lab-office`. On-demand self builds require
a real [ArkWeb probe](seams/host-startup-lsp.md#office) before downloading.
The jitless Office process keeps the Kit checks and delegates WASM work only.

## Upstream seam watch

`scripts/adaptation/seam_watch.py` fetches the pinned release of the packages
behind each compat area and reports provider/plugin seam signals; evidence lands
in `docs/evidence/upstream-seams/<version>.json` and is attached to the matching
`adaptation/compat.json` rows (`seamEvidence`).

Latest watch (0.3.0-rc.1): forge (provider seams in `dsh-experimental-forge*`),
liveshare (`dsh-experimental-liveshare{,-protocol}`), speech
(`dsh-experimental-speech-to-text-sensevoice`) show real provider seams and remain
`upstream-seam-candidate`; office-kit is already the upstream provider (our worker
only adapts the phone runtime); image/sharp has only a weak seam upstream.

## Forge migration plan

`docs/architecture/seams/forge-upstream-seam.md` records the feasibility study:
upstream `GitHubProvider` accepts any `GhRunner`, so the current load-time source
rewrite (`import { execa } ...` → `globalThis.__harmonyGh`) can become a package
patch that injects our guest runner at the registration site, keeping the upstream
provider/session/client UI intact.
