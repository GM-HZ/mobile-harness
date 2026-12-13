# Seam: Bash and session persistence package patches

- Upstream packages (npm `0.3.0-rc.1`, pinned by `runtime/harmonyos/dsh/package-lock.json`):
  - `@deepseek-ai/dsh-bash-local` (`lib/index.js`)
  - `@deepseek-ai/dsh-bash-sandbox` (`lib/index.js`)
  - `@deepseek-ai/dsh-session-persistence-jsonl` (`lib/index.js`)
- Ownership: [package patches](../../../patches/AGENTS.md) applied during assembly. The Host supplies the native fallback and command bridge.
- Upstream anchors before patching:
  - `await link(tmp, finalPath);` — exactly once in the session-persistence module;
  - Local Bash supplies `executable: "bash"` in its program descriptor. Sandboxed Bash supplies `"bash"` before `"-c"` in the command array. Both patches select `/bin/bash`.
  - native bash launcher expects `args.length === 2 && args[0] === '-c'` (one non-interactive command).
- Bash receives a non-interactive `-c` command, workspace cwd and inherited environment. A missing shell path can break command dispatch.
- When publishing a session, only `EACCES` from `link` triggers the native no-replace fallback. Other errors propagate. An existing session must never be overwritten.
- Prefer an upstream extension point when available. Keep these patches out of boot-time string rewrites.
- Check `upstream-anchors`, `patch-rehearsal` and `host-contracts` in G1, recovery in G2 and execution in G3. Rehearse upstream upgrades with `scripts/adaptation/bump.py`.
- History: 0.2.2-rc.5 pinned 2026-11.

### Session-persistence migration (2026-11-20)

The `await link(tmp, finalPath);` surface is now a package patch
(`patches/session-persistence-eacces-fallback.patch`) applied by
`scripts/build/harmonyos_dsh.py`; the boot hook no longer rewrites it. The
contract is: patched module contains the native fallback, `dsh-client.cjs`
defines `globalThis.__dshClientRenameNoReplace`, and no boot-time replacement
targets this file. Validated by a real patched build + G2 recovery.

### Bash command migration (2026-11-20)

`dsh-bash-local` and `dsh-bash-sandbox` now ship patched argv literals
(`"/bin/bash"`), applied by `harmonyos_dsh.py` from `patches/series.json`; the
`replacePinned` boot hook and the `registerHooks` source rewrite were removed.
Contract: both modules contain the patched literal and `dsh-client.cjs` contains
no replacement for the old anchor. Validated by a real patched build + G2.

### HarmonyOS 工作区命令

`bash-sandbox-shell-path.patch` 在准备命令时保留原始 argv、策略和取消信号。
只有 `workspace-write` 的准备阶段抛出 `SandboxUnavailableError` 时，才说明命令尚未执行、
文件工具仍可用和单次授权范围。沿用上游审批，禁止静默重试或修改会话模式。
已取消、只读、普通拒绝和进程启动后的错误保持原样。G1 `host-contracts` 对装配层模拟这些准备结果。
