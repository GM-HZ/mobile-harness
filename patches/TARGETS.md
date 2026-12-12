# Patch targets

One row per patch in `patches/series.json`. Every patch is rehearsed with
`python3 scripts/adaptation/patch_rehearsal.py` (G1 `patch-rehearsal`) before a
build can use it.

| Patch | Package · file | Anchor / marker | Why | Failure mode | Gate |
| --- | --- | --- | --- | --- | --- |
| `session-persistence-eacces-fallback.patch` | `@deepseek-ai/dsh-session-persistence-jsonl` · `lib/index.js` | anchor `await link(tmp, finalPath);` → marker `globalThis.__dshClientRenameNoReplace(tmp, finalPath)` | HarmonyOS denies `link(2)` (EACCES) for the publish path; fall back to native `renameNoReplace` | session publish fails with errno 13; publish retry loops | G1 anchors/contracts, G2 recovery |
| `bash-local-shell-path.patch` | `@deepseek-ai/dsh-bash-local` · `lib/index.js` | `"bash"` → `"/bin/bash"` in the `-c` argv | guest shell is `/bin/bash`; keeps boot free of module rewriting | bash tool spawn fails (`ENOENT`) or falls back to a different shell | G1 anchors/contracts, G2 exec/recovery |
| `bash-sandbox-shell-path.patch` | `@deepseek-ai/dsh-bash-sandbox` · `lib/index.js` | `"bash"` → `"/bin/bash"` in the `-c` argv | prepare the guest argv and surface one-shot approval guidance only when workspace confinement is unavailable | shell launch fails or suggests a session-wide change | G1 anchors/contracts, G3 coding |
| `settings-client-recovery.patch` | `@deepseek-ai/dsh-client-ui-settings-general` · `lib/client.js` | inserts recovery and notices registrations at `function apply(ctx){`; marker `registerMobileHarnessRecovery(ctx);` | General Settings opens native recovery, notices and ZIP import. A one-time page after DeepSeek account setup offers the same import dialog | a row is missing, duplicated, or fails to register | G1 host-contracts, G2 recovery |
| `forge-github-guest-runner.patch` | `@deepseek-ai/dsh-experimental-forge-github` · `lib/index.js` | `ghRunner(resolved)` → `globalThis.__harmonyGhRunner ?? ghRunner(resolved)` at `ctx.forge.register` | run `gh` inside the guest instead of rewriting the execa import at boot | forge panel/GitHub status fails or falls back to host gh (unavailable) | G1 anchors/contracts, G2 forge |
| `settings-notifications.patch` | `@deepseek-ai/dsh-settings` · `lib/index.js` | `if (notifyOnly) return [];` | compute live revision events without reading inherited fields for discarded forms | stale settings or lost revision events | G1 patch-rehearsal, G2 recovery |
| `office-arkweb.patch` | `@deepseek-ai/libreoffice-kit` · `lib/worker.js` | `await bridge.run(workerData, document` | self on-demand only, after Kit document validation | conversion fails before an output is produced | G1 patch-rehearsal, G3 Office |
| `web-html-lazy.patch` | `@deepseek-ai/dsh-tool-web` · `lib/index.js` | `htmlConverter().turndown(content)` | load the DOM converter on the first HTML result only | missing HTML filtering or table output | G1 patch-rehearsal, carrier parity |
| `typert-initial.patch` | `@deepseek-ai/dsh-typert-loader` · `lib/index.js` | `const initial = new Set(configured);` | index initial contributors once, recheck live on async registration | missing or disabled contributors | G1 patch-rehearsal, G2 plugin update |
| `installation-scope.patch` | `@deepseek-ai/dsh-app-boot` · `lib/index.js` | `mh-installation.json` | reuse immutable package resolution and per-pass real paths, retain profile and missing-layer scan | missing dependencies during first launch | G1 patch-rehearsal, G2 recovery |
| `self-lsp-enable.patch` | `@deepseek-ai/dsh-plugin-manager` · `lib/index.js` | `await prepare(this.abort.signal);` | self only, prepare language servers before bundle selection | enabled provider with no server | G1 patch-rehearsal, G3 LSP |
| `self-ts-worker.patch` | `typescript-language-server` · `lib/cli.mjs` | `return new IpcChildServerProcess(worker);` | self tsserver over Worker messages | TS queries return no results after fork failure | G1 patch-rehearsal, G3 LSP |
| `history-zip-reuse.patch` | `@deepseek-ai/dsh-deepseek-chat-import` · `lib/index.js` | `function mobileImportId(` | Reuse attached sessions for the same export in one workspace without replacing follow-ups. | History import unavailable or incorrect target | G1 patch-rehearsal · G2 emulator-chat-import-ui / emulator-chat-import |
| `history-zip-client.patch` | `@deepseek-ai/dsh-deepseek-chat-import` · `lib/client.js` | `function MobileHistoryEntry(` | Reuse the owner dialog from onboarding and settings only. Select the registered default workspace by identity. | History import unavailable or incorrect target | G1 patch-rehearsal · G2 emulator-chat-import-ui / emulator-chat-import |
| `history-zip-preference.patch` | `@deepseek-ai/dsh-client-ui-settings-general` · `lib/index.js` | `historyImportSeen: z.boolean().volatile()` | Remember the onboarding choice in the same durable scope as the preview notice. | History import unavailable or incorrect target | G1 patch-rehearsal · G2 emulator-chat-import-ui / emulator-chat-import |

Each row corresponds to a section in `docs/architecture/seams/` or a compat
decision; if upstream changes the anchor, `scripts/adaptation/bump.py` and the
G1 gates fail before a build is attempted.
