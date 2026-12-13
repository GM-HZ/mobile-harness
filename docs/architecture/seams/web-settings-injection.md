# Seam: web settings client injection

- Upstream package: `@deepseek-ai/dsh-client-ui-settings-general` (`lib/client.js`), npm `0.3.0-rc.1`.
- Code: `patches/settings-client-recovery.patch`, `runtime/harmonyos/web/settings-recovery.js`, and `apps/harmonyos/entry/src/main/ets/pages/Index.ets`.
- Anchor: `function apply(ctx){` must appear exactly once.
- The package patch registers the recovery and copyright rows through the `settings.general.item` slot. AppGallery adds its privacy row through its variant overlay. The native app opens the copyright page for either variant and displays the licensed texts from raw resources.
- Failure mode: the module fails to load or a row is missing or registered twice. The host contract asserts that the bundled copyright row has one registration and one navigation target.
- Replacement strategy: retire the [package patch](../../../patches/AGENTS.md) when upstream can register the rows directly.
- Gate: G1 (upstream anchors and host contracts), G2 (recovery acceptance), G4 (packaged license resources).
- DSH 0.3 owns history import. The mobile patch no longer adds an import row, onboarding step or saved preference.

### Migration (2026-11-20)

Converged to a package patch. Validation: layer contains
`registerMobileHarnessRecovery(ctx);`, `stage-harmonyos.py` has no write and
`DshEngine.ets` has no copy override, HAP contains no `dsh-settings-client.js`,
G1 `host-contracts` passes and G2 recovery passes on the patched build.
