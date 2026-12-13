#!/usr/bin/env python3
"""G1 behavior contracts: apply our boot-time transformations to the assembled
upstream sources and verify the results stay valid and contain the expected
behavior. Needs the assembled DSH layer (otherwise exit 2 = skipped).

Checks:
  1. settings client injection keeps one apply(ctx) entry and yields valid JS;
  2. bash module command replacement yields the /bin/bash literal and valid JS;
  3. session-persistence replacement is still present in dsh-client.cjs and the
     upstream anchor still exists (the exact replacement expression is executed
     only at boot, so syntax-level validation is the contract here).
  4. mobile drawer timings and the shipped plugin display index are consistent.
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from dsh_layer import locate_layer, open_layer

ROOT = Path(__file__).resolve().parents[2]
SETTINGS = "dsh/node_modules/@deepseek-ai/dsh-client-ui-settings-general/lib/client.js"
BASH_MODULES = [
    "dsh/node_modules/@deepseek-ai/dsh-bash-local/lib/index.js",
    "dsh/node_modules/@deepseek-ai/dsh-bash-sandbox/lib/index.js",
]
SESSION = "dsh/node_modules/@deepseek-ai/dsh-session-persistence-jsonl/lib/index.js"
APP_BOOT = "dsh/node_modules/@deepseek-ai/dsh-app-boot/lib/index.js"
SEARCH = "dsh/node_modules/@deepseek-ai/dsh-tool-fs-search/lib/index.js"
APPGALLERY_PROFILE = "...initialProfile?.patches ?? loadOptionalPatches(binName, context.patchPath) ?? [],"
APPGALLERY_SEARCH = "\tconst workdir = exec.agent === void 0 ? process.cwd() : await ctx.workingDirectory.ensure(exec.agent, exec.signal);"
ANCHOR = '"bash",\n\t\t\t"-c",'


def node_check(source):
    with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False) as handle:
        handle.write(source)
        path = handle.name
    try:
        return subprocess.run(["node", "--check", path], capture_output=True, text=True)
    finally:
        Path(path).unlink(missing_ok=True)


def main():
    parser = __import__("argparse").ArgumentParser(description=__doc__)
    parser.add_argument("--layer")
    args = parser.parse_args()
    layer = locate_layer(args.layer)
    if not layer:
        print("SKIP host contracts: assembled DSH layer unavailable", file=sys.stderr)
        return 2
    failures = []
    checked = []
    with open_layer(layer) as members:
        # Assert the final phone layout independently of the pruning expressions.
        from runpy import run_path
        packaging = run_path(str(ROOT / "scripts/build/harmonyos_dsh.py"))
        # G4 checks the actual signed-library slots. Keep npm metadata but
        # forbid ZIP entries at both mount points, even in the optional ZIP.
        bound = set(packaging["IMAGE_BINDINGS"])
        native = set(packaging["NATIVE_MODULES"]) - bound
        required = native | {name.split("/lib/")[0] + "/package.json" for name in bound}
        missing = sorted(name for name in required if "dsh/node_modules/" + name not in members)
        conflicts = sorted(name for name in bound if "dsh/node_modules/" + name in members)
        desktop = [name for name in members if name.endswith((".dll", ".exe")) or
                   ("/@img/sharp-" in name and "-linux-arm64/lib/" in name and
                    (".so." in name or name.endswith(".node")))]
        checked.append({"id": "mobile-native-layout", "ok": not (missing or desktop or conflicts)})
        if missing or desktop or conflicts:
            failures.append(f"DSH native layout: missing {missing}, unexpected {desktop}, binding conflicts {conflicts}")
        settings = members[SETTINGS].read(SETTINGS).decode()
        voice = "dsh/node_modules/@deepseek-ai/dsh-experimental-voice-input-bundle/cordis.patch.yml"
        voice_config = members[voice].read(voice).decode()
        local = (voice_config.count("defaultProvider: sensevoice-local") == 1 and
                 "defaultProvider: auto" not in voice_config)
        checked.append({"id": "voice-local-default", "ok": local})
        if not local:
            failures.append("Voice input must retain local recognition until a user chooses another provider")
        marker = "registerMobileHarnessRecovery(ctx);"
        stage = (ROOT / "scripts/build/stage-harmonyos.py").read_text()
        engine = (ROOT / "apps/harmonyos/entry/src/main/ets/runtime/DshEngine.ets").read_text()
        no_stage_override = ('dsh-settings-client.js").write_text' not in stage
                             and "copyGuest(context, 'dsh-settings-client.js'" not in engine)
        notices_registered = (settings.count('id: "mobile-harness-notices"') == 1
                              and settings.count('"/.mobile-harness/notices"') == 1)
        syntax = node_check(settings)
        ok = marker in settings and notices_registered and no_stage_override and syntax.returncode == 0
        checked.append({"id": "settings-client-patch", "ok": ok,
                        "marker": marker in settings, "noticesRegistered": notices_registered,
                        "noStageOverride": no_stage_override})
        if not ok:
            failures.append(f"settings client contract: marker={marker in settings} "
                            f"notices={notices_registered} noStageOverride={no_stage_override} syntax={syntax.returncode} "
                            f"{syntax.stderr.strip()[:200]}")
        boot_no_replacement = ANCHOR not in (ROOT / "packages/dsh-host/dsh-client.cjs").read_text()
        for module in BASH_MODULES:
            source = members[module].read(module).decode()
            if module.endswith("/dsh-bash-local/lib/index.js"):
                patched = ('executable: "/bin/bash"' in source and
                           'this.program.executable,\n\t\t\t"-c",' in source and 'executable: "bash"' not in source)
            else:
                patched = '"/bin/bash",\n\t\t\t"-c",' in source
            syntax = node_check(source)
            ok = patched and boot_no_replacement and syntax.returncode == 0
            if module.endswith("/dsh-bash-sandbox/lib/index.js"):
                contract = subprocess.run(["node", str(ROOT / "tests/contract/workspace-bash.cjs")],
                                          input=source, text=True, capture_output=True, timeout=30)
                if contract.returncode:
                    failures.append("workspace Bash contract: " + contract.stderr.strip())
                    ok = False
            module_id = module.rsplit("/", 1)[0].rsplit("/", 1)[-1]
            checked.append({"id": "bash-command-" + module_id, "ok": ok, "mode": "patched"})
            if not ok:
                failures.append(f"{module}: patched={patched} bootNoReplacement={boot_no_replacement} "
                                f"syntax={syntax.returncode} {syntax.stderr.strip()[:200]}")
        forge_module = "dsh/node_modules/@deepseek-ai/dsh-experimental-forge-github/lib/index.js"
        forge = members[forge_module].read(forge_module).decode()
        host = (ROOT / "packages/dsh-host/dsh-native-web.cjs").read_text()
        dependencies = "dsh/node_modules/@deepseek-ai/dsh-tool-workspace-dependencies/lib/index.js"
        source = members[dependencies].read(dependencies).decode()
        context = subprocess.run(["node", str(ROOT / "tests/contract/runtime-context.cjs"), "--assembled"],
                                 input=source, text=True, capture_output=True, timeout=30)
        checked.append({"id": "workspace-package-inventory", "ok": context.returncode == 0})
        if context.returncode:
            failures.append("workspace runtime context: " + context.stderr[:240])
        forge_marker = "globalThis.__harmonyGhRunner ?? ghRunner(resolved)"
        ok = forge_marker in forge and "__harmonyGhRunner" in host and "const execa = globalThis.__harmonyGh;" not in host
        checked.append({"id": "forge-guest-runner", "ok": ok})
        if not ok:
            failures.append("forge contract: patched registration + guest runner adapter + no boot rewrite")
        profile = members[APP_BOOT].read(APP_BOOT).decode()
        # Guard the actual packed CSS, including the delayed visibility change.
        ui = "dsh/node_modules/@deepseek-ai/dsh-client-ui-layout/lib/client.js"
        css = members[ui].read(ui).decode()
        motion = (css.count("transition:transform 140ms") == 2
                  and "visibility 0s linear 140ms" in css and "transition:opacity 140ms" in css
                  and re.search(r"prefers-reduced-motion:reduce\)\{[^{}]*drawerMask\{transition:none\}", css)
                  and re.search(r"data-sidebar-instant[^{}]*sidebarCol\{transition:none\}", css))
        checked.append({"id": "drawer-motion", "ok": bool(motion)})
        if not motion:
            failures.append("drawer transitions, instant dismissal or reduced motion changed")
        index = "dsh/mh-plugin-meta.json"
        metadata = json.loads(members[index].read(index)) if index in members else {}
        ok = bool(metadata) and all(
            name.startswith("@deepseek-ai/dsh-") and name.count("/") == 1
            and "dsh/node_modules/" + name + "/lib/index.js" in members
            and not set(item).difference({"title", "description", "icon"})
            for name, item in metadata.items())
        ok = ok and 'this.interception.packageDir(specifier, parentURL)' in profile
        checked.append({"id": "installation-plugin-meta", "ok": ok, "packages": len(metadata)})
        if not ok:
            failures.append("missing or invalid installation plugin display index")
        filtered = profile.replace(APPGALLERY_PROFILE,
            "...globalThis.__harmonyStoreSettings(initialProfile?.patches ?? loadOptionalPatches(binName, context.patchPath) ?? []),")
        search = members[SEARCH].read(SEARCH).decode()
        delegated = search.replace(APPGALLERY_SEARCH, APPGALLERY_SEARCH + "\n\treturn globalThis.__harmonyWorkspaceSearch("
            "workdir, exec.signal, toolName, argv, rawOutputMaxBytes, SearchError);")
        mobile_bundles = ROOT / "packages/bundles/mobile"
        appgallery_patch = (mobile_bundles / "dsh-client.patch.yml").read_text() + (mobile_bundles / "appgallery.patch.yml").read_text()
        restricted = all(f"- id: {name}\n  disabled: true" in appgallery_patch for name in (
            "plugin-manager", "mcp-manager", "terminal-controller", "tool-bash", "tool-pwsh", "workflow-ptc",
            "ptc-runtime", "tool-registry-ptc", "office-kit", "mcp-account", "action-cards", "client-ui-action-cards",
            "creation-recommendations", "client-ui-creation-recommendations",
            "plugin-recommendations", "client-ui-plugin-recommendations"))
        boot_isolated = all(point in host for point in (
            "const launchGuest = appGallery ? undefined : installProotSpawn(workspace);",
            "if (appGallery) patchFiles.push(appGalleryPatch);",
            "globalThis.__harmonyStoreSettings = appGallerySettings;",
            "globalThis.__harmonyWorkspaceSearch = createWorkspaceSearch(",
            "require(path.join(root, 'dsh-native-image.cjs'))",
        ))
        ok = (profile.count(APPGALLERY_PROFILE) == search.count(APPGALLERY_SEARCH) == 1 and restricted and boot_isolated
              and node_check(filtered).returncode == node_check(delegated).returncode == 0)
        checked.append({"id": "appgallery-native-host", "ok": ok})
        if not ok:
            failures.append("AppGallery contract: isolated Host, restricted overlay, valid profile and search hooks")
        host = (ROOT / "packages/dsh-host/dsh-native-web.cjs").read_text()
        manager = "dsh/node_modules/@deepseek-ai/dsh-plugin-manager/lib/index.js"
        api = members[manager].read(manager).decode()
        ok = all(marker in api for marker in ("installBundle(spec, options) {", "async cancelInstall(requestId)",
                                             "removeBundle(name) {", "async updateBundle(name, version, options)"))
        ok = ok and all(marker in host for marker in (
            "profiles/web/node_modules/dshmarket/lib", "if (!restrictedMode && url.startsWith(marketRoot))",
            "marketModule(marketRoot, url, result, undiciUrl, typeof WebAssembly === 'undefined')"))
        if not ok:
            failures.append("community market lost profile isolation or PluginManager lifecycle")
        checked.append({"id": "community-market-bridge", "ok": ok})
        session = members[SESSION].read(SESSION).decode()
        boot = (ROOT / "packages/dsh-host/dsh-client.cjs").read_text()
        replacement = "globalThis.__dshClientRenameNoReplace(tmp, finalPath)"
        patched = replacement in session
        boot_owns_hook = "await link(tmp, finalPath);" in boot
        ok = patched and not boot_owns_hook and "globalThis.__dshClientRenameNoReplace = " in boot
        if not ok:
            failures.append("session-persistence contract: patched layer + helper defined + no boot-time replacement")
        checked.append({"id": "session-persistence-contract", "ok": ok, "mode": "patched"})
    result = {"layer": str(layer), "checked": checked, "failures": failures, "ok": not failures}
    print(json.dumps(result, indent=2))
    if failures:
        for failure in failures:
            print("FAIL", failure, file=sys.stderr)
        return 1
    print(f"G1 host contracts OK: {len(checked)} contracts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
