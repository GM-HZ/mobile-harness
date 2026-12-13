#!/usr/bin/env python3
"""G1: guard the real-device regressions fixed on 2026-11-21.

These are host/test invariants that are cheap to check and expensive to
rediscover on hardware:

1. `/bin/bash` (patched bash argv) must route through the packaged PRoot spawn
   path, like `bash`; otherwise signed real-device builds hit PRoot's
   signed-exec loader handoff ("embedded loader descriptors").
2. The bash exit-status cell is ASCII digits + binary padding; the parser must
   extract digits instead of requiring exactly three digits.
3. Each probe requires its own `*_DONE` marker and a clean Bash completion.
4. device_lab requires the probe's `ok:true`, and verify rejects a Host that
   becomes unhealthy after startup.
5. Embedded Host startup uses jitless, and children keep their intended
   descriptors while avoiding an unsupported bulk-close syscall.
6. Archive extraction publishes a reusable identity only for a completed layer.
7. A G3 model selection must not invent an unsupported reasoning effort.
8. A failed model turn must be reported before the polling deadline.
9. Only a byte-identical copy may select a packaged command in a self build.
"""
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
HOST = ROOT / "packages/dsh-host/dsh-native-web.cjs"
PROBE = ROOT / "tests/smoke/mate60-proot-exec.py"
DEVICE_LAB = ROOT / "scripts/adaptation/device_lab.py"
NATIVE = ROOT / "runtime/harmonyos/native"


def verify_rejects_unhealthy_host():
    verify = runpy.run_path(str(ROOT / "tests/smoke/mate60-verify.py"))
    normal = {"mode": "normal", "pending": False}
    cases = (({"mode": "safe", "pending": True}, 200), (normal, 503))
    with TemporaryDirectory() as directory:
        output = Path(directory) / "verify.json"
        for state, status in cases:
            device = SimpleNamespace(
                target="fixture", port=19670, start=lambda: "started", ready=lambda: 1,
                hdc=lambda *_args: "{}", state=lambda: state, web_status=lambda: status,
                rpc=lambda method, _args: [] if method == "pluginManager/listBundles" else {},
            )
            try:
                verify["run"](device, output)
            except SystemExit:
                evidence = json.loads(output.read_text())
                if evidence.get("ok") is not False or evidence.get("state") != state or evidence.get("web") != status:
                    return False
            else:
                return False
    return True


def exec_requires_clean_bash_completion():
    record = runpy.run_path(str(PROBE))["record_probe_result"]
    command = "echo G3_TEST_DONE"
    calls = [{"name": "bash", "callId": "fixture", "arguments": json.dumps({"command": command})}]
    cases = (
        ("", []),
        ("\n[exit code: 7]", ["nonzeroExit"]),
        ("\n[killed by signal: SIGTERM]", ["signal"]),
        ("\n[timed out after 5000ms]", ["timedOut"]),
        ("\n[stderr]\n[output truncated; full output: (unavailable)]", ["truncated"]),
    )
    for suffix, expected in cases:
        result = {"toolCallId": "fixture", "isError": False, "content": [{"text": "G3_TEST_DONE" + suffix}]}
        evidence = {}
        record(evidence, command, calls, [result])
        if evidence["bashCompletionErrors"] != expected or evidence["ok"] is not (not expected):
            return False
    return True


def probe_preserves_model_defaults():
    select = runpy.run_path(str(PROBE))["select_default_model"]
    model = {"provider": "fixture", "model": "test"}
    for effort in ({}, {"reasoningEffort": "off"}, {"reasoningEffort": "high"}):
        calls = []
        device = SimpleNamespace(rpc=lambda method, args: calls.append((method, args)))
        select(device, "fixture-session", {**model, **effort})
        expected = {"sessionId": "fixture-session", **model, **effort}
        if calls != [("session/selectModel", {"request": expected})]:
            return False
    return True


def probe_reports_failed_turn():
    prompt = runpy.run_path(str(PROBE))["prompt"]
    failure = {"kind": "error", "error": {"code": "TRANSPORT", "message": "private diagnostics"}}
    end = {"seq": 1, "type": "turn/end", "data": {"turn": 1, "reason": failure}}
    responses = iter([{"records": []}, {}, {"records": [{"event": end}]}])
    device = SimpleNamespace(rpc=lambda *args, **kwargs: next(responses))
    try:
        prompt(device, "fixture", "probe", timeout=1)
    except AssertionError as error:
        return "TRANSPORT" in str(error) and "private diagnostics" not in str(error)
    except StopIteration:
        return False  # Polled again after the terminal event.
    return False


def device_lab_checks_lock_before_launch():
    # Even the status subcommand can bring the app to the foreground.
    import fcntl
    import io
    lab_main = runpy.run_path(str(DEVICE_LAB))["main"]
    with TemporaryDirectory() as tmp:
        lock = Path(tmp) / "lab.lock"
        with lock.open("w") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            with patch.dict(lab_main.__globals__, LOCK=lock, detect=lambda _: "fixture", status=None), \
                    patch.object(sys, "stderr", io.StringIO()):
                for args in (["status"], ["run", "--suite", "daily"]):
                    with patch.object(sys, "argv", ["device_lab.py", *args]):
                        if lab_main() != 3:
                            return False
    return True


def coding_approval_contract():
    coding = runpy.run_path(str(ROOT / "tests/smoke/mate60-coding.py"))
    matches = coding["matching_request"]
    frame = {"event": "approval/request", "agentId": "ours",
             "request": {"toolName": "bash", "callId": "one"}}
    call = {"name": "bash", "callId": "one", "arguments": json.dumps(coding["REQUEST"])}
    rows = [{"type": "tool/call", "data": call}]
    if not matches(frame, "ours", rows) or matches(frame, "other", rows) or matches(frame, "ours", rows * 2):
        return False
    for changes in ({"callId": "other"}, {"name": "edit"},
                    {"arguments": json.dumps({**coding["REQUEST"], "workdir": ".."})},
                    {"arguments": json.dumps({**coding["REQUEST"], "command": "node another.cjs"})}):
        if matches(frame, "ours", [{"type": "tool/call", "data": {**call, **changes}}]):
            return False
    return True


def signed_command_copy_contract():
    tool = runpy.run_path(str(ROOT / "runtime/harmonyos/tools/mh-exec.py"))
    for status, code, message in [(0, 0, "CHILD_EXIT 0"), (127 << 8, 127, "CHILD_EXIT 127"),
                                  (15, 1, "CHILD_SIGNAL 15")]:
        with patch("sys.stdout", io.StringIO()) as output, patch("sys.stderr", io.StringIO()) as diagnostics:
            if tool["report_exit"](status) != code or output.getvalue() or diagnostics.getvalue() != message + "\n":
                return False
    dispatch = tool.get("exec_packaged_copy")
    if not dispatch:
        return False
    with TemporaryDirectory() as directory:
        original = Path(directory) / "trusted"
        alias = Path(directory) / "alias"
        alias.symlink_to(original)
        data = b"a" * (1024 * 1024) + b"z"
        original.write_bytes(data)
        args = ["./renamed", "arg with space"]
        with patch("os.execve") as execute:
            for different in (b"", data[:-1], data[:-1] + b"x", data + b"x"):
                dispatch(different, args, (str(original),))
            dispatch(data, args, (str(alias),))
            if execute.called:
                return False
            dispatch(data, args, (str(original),))
            return execute.call_count == 1 and execute.call_args.args[:2] == (str(original), args)


def daily_checks_visible_text():
    daily = runpy.run_path(str(PROBE.with_name("mate60-daily.py")))
    marker = "MH0123456789"

    def accepted(*parts, calls=()):
        rows = [{"type": "assistant/message", "data": {"message": {"content": list(parts)}}}]
        try:
            daily["check_recall"](calls, rows, marker)
        except daily["coding"]["CodingFailure"]:
            return False
        return True

    exact = {"type": "text", "text": marker}
    note = {"type": "reasoning", "text": "fixture"}
    return (accepted(note, exact) and not accepted({**exact, "type": "reasoning"})
            and not accepted(note, {**exact, "text": marker + "!"})
            and not accepted(exact, {"type": "text", "text": "extra"})
            and not accepted(exact, calls=[{}]))


def main():
    host = HOST.read_text()
    probe = PROBE.read_text()
    device_lab = DEVICE_LAB.read_text()
    failures = []
    # Rotation can drop a previous event while a new one appears. Counts alone miss it.
    daily = runpy.run_path(str(PROBE.with_name("mate60-daily.py")))
    class RotatingLog:
        def __init__(self):
            self.stamp = 0

        def hdc(self, *args):
            self.stamp += 1
            return (f"12-13 12:00:0{self.stamp} 42 DSHClient web cache trim requested\n"
                    "12-13 12:00:00 42 DSHClient turn delay granted\n"
                    "12-13 12:00:01 45 DSHClient web cache trim unavailable")

    device = RotatingLog()
    earlier = daily["lifecycle_signals"](device, "42")
    later = daily["lifecycle_signals"](device, "42")
    if "signal_delta" not in daily or daily["signal_delta"](earlier, later) != {
        "webTrim": 1, "webTrimFailed": 0, "granted": 0, "released": 0, "already expired": 0, "unavailable": 0
    }:
        failures.append("daily lifecycle events must tolerate log rotation and ignore other processes")
    release = subprocess.run([sys.executable, str(ROOT / "tests/contract/release-metadata.py")],
                             capture_output=True, text=True, timeout=20)
    if release.returncode:
        failures.append("release candidate identity: " + release.stderr.strip())
    if not daily_checks_visible_text():
        failures.append("daily recall must compare only visible text exactly and reject tool calls")
    if "program === 'bash' || program === '/bin/bash'" not in host:
        failures.append("host spawn no longer routes /bin/bash through the packaged path")
    if "program !== 'bash' && program !== '/bin/bash'" not in host:
        failures.append("__harmonyProotSpawn no longer accepts /bin/bash")
    if "replace(/\\D/g, '')" not in host:
        failures.append("bash status parser no longer extracts digits from padded status")
    if "^\\d{3}$" in host:
        failures.append("bash status parser regressed to requiring three digits")
    if "proxyEnv" not in host or "'HTTPS_PROXY'" not in host:
        failures.append("guest gh runner no longer forwards proxy environment variables")
    engine_path = ROOT / "apps/harmonyos/entry/src/main/ets/runtime/DshEngine.ets"
    native_stage = subprocess.run([sys.executable, str(ROOT / "tests/contract/native-stage.py")],
                                  capture_output=True, text=True, timeout=30)
    if native_stage.returncode:
        failures.append("native stage invalidation: " + native_stage.stderr.strip())
    layout = subprocess.run([sys.executable, str(ROOT / "tests/contract/dsh-zod.py")],
                            capture_output=True, text=True, timeout=30)
    if layout.returncode:
        failures.append("DSH dependency layout: " + layout.stderr.strip())
    lsp = subprocess.run(["node", str(ROOT / "tests/contract/lsp-delivery.mjs")],
                         capture_output=True, text=True, timeout=30)
    if lsp.returncode:
        failures.append("self LSP delivery: " + lsp.stderr.strip())
    browser = subprocess.run(["node", str(ROOT / "tests/contract/office-arkweb.cjs")],
                             capture_output=True, text=True, timeout=30)
    if browser.returncode:
        failures.append("Office ArkWeb probe: " + browser.stderr.strip())
    for case in ("office-delivery", "office-idle"):
        office = subprocess.run(["node", str(ROOT / f"tests/contract/{case}.cjs")],
                                capture_output=True, text=True, timeout=30)
        if office.returncode:
            failures.append(f"{case} contract: " + office.stderr.strip())
    engine = engine_path.read_text()
    index = (ROOT / "apps/harmonyos/entry/src/main/ets/pages/Index.ets").read_text()
    if "plugin-snapshot" not in engine or "restartWithPluginRollback" not in engine:
        failures.append("plugin snapshot/rollback wiring missing from DshEngine")
    for name, source in (("archive-unpack-cache", engine_path), ("late-host", engine_path),
                         ("zod-upgrade", engine_path),
                         ("background-keeper", engine_path.parent / "BackgroundKeeper.ets"),
                         ("web-memory", engine_path.parent / "WebMemory.ets"),
                         ("mobile-stability", engine_path.parent.parent / "pages/Index.ets"),
                         ("page-reconnect", engine_path.parent.parent / "pages/Index.ets")):
        contract = subprocess.run(["node", str(ROOT / f"tests/contract/{name}.cjs"), str(source)],
                                  capture_output=True, text=True, timeout=30)
        if contract.returncode:
            failures.append(f"{name} contract: " + contract.stderr.strip())
    if "回滚插件配置" not in index:
        failures.append("plugin rollback action missing from the recovery UI")
    compat = (ROOT / "runtime/harmonyos/compat/dsh-harmony-forge.cjs").read_text()
    if "__harmonyPackagedShell" not in host or "createGhRunner(\n      (cwd, command, environment)" not in host:
        failures.append("forge gh no longer routes through the packaged shell helper")
    if "child.once('exit', code => setTimeout(() => finish(" not in compat:
        failures.append("forge gh child lifecycle no longer handles exit-only children")
    if "done.group(1) in lines" not in probe or "done is not None and all(markers.values())" not in probe:
        failures.append("probe success no longer uses its own *_DONE marker")
    if not exec_requires_clean_bash_completion():
        failures.append("exec probe accepts a failed or incomplete Bash result")
    if not probe_preserves_model_defaults():
        failures.append("G3 probe overrides the default model's reasoning effort")
    if not probe_reports_failed_turn():
        failures.append("G3 probe masks a terminal model failure or discloses private diagnostics")
    if not device_lab_checks_lock_before_launch():
        failures.append("busy device lab must not launch the app")
    if not coding_approval_contract():
        failures.append("coding probe approval must match a single exact test call in its own session")
    if not signed_command_copy_contract():
        failures.append("self command copy did not select only an identical packaged original with unchanged argv")
    if 'probe.get("ok") is True' not in device_lab:
        failures.append("device_lab no longer requires the probe's ok:true")
    if not verify_rejects_unhealthy_host():
        failures.append("device verify does not reject a Host that became unhealthy after startup")
    nativehost = (NATIVE / "nativehost.c").read_text()
    if ('"node", "--jitless", "--expose-internals"' not in nativehost or "MH_SELF_BUILD" in nativehost
            or "dsh-host-jitless" in nativehost or "dsh-host-jitless" in engine):
        failures.append("embedded Host startup must use jitless on every launch")
    descriptor_calls = {
        "workflow-broker.c": ("STDERR_FILENO + 1, -1", "STDIN_FILENO + 1, -1"),
        "ptc-supervisor.c": ("STDERR_FILENO + 1, 7",),
        "poc.c": ("STDERR_FILENO + 1, status_channel",),
    }
    for name, arguments in descriptor_calls.items():
        source = (NATIVE / name).read_text()
        if "SYS_close_range" in source or any(f"close_child_descriptors({args})" not in source for args in arguments):
            failures.append(f"{name} no longer closes child descriptors with the expected IPC exceptions")
    shell = (NATIVE / "poc.c").read_text()
    lsp_config = (ROOT / "packages/bundles/mobile-lsp/cordis.patch.yml").read_text()
    ts, _, pyright = lsp_config.partition("          python:")
    if (not pyright or ts.count("MH_LSP_SERVER: typescript") != 1 or "MH_LSP_SERVER" in pyright
            or "dsh_test && host_paths && typescript_stdio(shell)" not in shell
            or not all(key in shell for key in ("MH_LSP_SERVER=typescript", "/toolchains/lsp-",
                       "/node_modules/typescript-language-server/lib/cli.mjs", "libguest_py_", "/lib-dynload/"))
            or shell.count("if (ts_stdio && python_extension(packaged[n].name, packaged[n].guest)) continue;") != 2):
        failures.append("only the on-demand TypeScript stdio server may omit Python extension bindings")
    if not all(f"pipe2(shell_{stream}, O_CLOEXEC)" in shell for stream in ("stdin", "stdout", "stderr")) or \
            "streaming ? shell_stdin[0]" not in shell or "shell->stdin_fd = shell_stdin[1]" not in shell:
        failures.append("guest stdio must preserve separate pipes and the parent write end for LSP")
    descriptors = (NATIVE / "child-descriptors.h").read_text()
    if not all(check in descriptors for check in ('opendir("/proc/self/fd")', "fd == own", "fd == keep")):
        failures.append("child descriptor cleanup must preserve its directory and IPC descriptors")
    staging = (ROOT / "scripts/build/stage-harmonyos.py").read_text()
    if '"child-descriptors.h"' not in staging:
        failures.append("HarmonyOS native staging omits the child descriptor helper")
    if failures:
        for failure in failures:
            print("FAIL", failure, file=sys.stderr)
        return 1
    print("G1 host regressions OK: bash routing, padded status, probe acceptance, startup and child descriptors")
    return 0


if __name__ == "__main__":
    sys.exit(main())
