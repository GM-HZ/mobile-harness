"""G3: edit a small project, review its diff, and run its test once on a USB phone.

Use the existing cloud account. Only a matching test command can receive a
one-shot response, after checking both file contents and its live call ID.
"""
import argparse
import base64
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import queue
import re
import runpy
import subprocess
import time
import urllib.parse
import urllib.request
import uuid

HERE = Path(__file__).parent
probe = runpy.run_path(str(HERE / "mate60-proot-exec.py"))
approval_events = runpy.run_path(str(HERE / "emulator-ptc-approval.py"))["approval_events"]
lab = runpy.run_path(str(HERE.parents[1] / "scripts/adaptation/device_lab.py"))
ORIGINAL = "module.exports = (total, size) => Math.floor(total / size);\n"
FIXED = ORIGINAL.replace("floor", "ceil")
TEST = """const assert = require('node:assert/strict');
require('node:fs').appendFileSync('runs.txt', 'run\\n');
const pages = require('./pages.cjs');
assert.equal(pages(0, 10), 0);
assert.equal(pages(10, 10), 1);
assert.equal(pages(11, 10), 2);
console.log('PAGINATION_TEST_OK');
"""
COMMAND = "node test.cjs && echo CODING_DONE"
ARGS = {"description": "Run pagination tests", "command": COMMAND}
REQUEST = {**ARGS, "sandbox_permissions": "danger-full-access",
           "justification": "仅为运行分页测试申请本次命令的应用权限，文件访问不限于工作区。"}
PORT = ("tcp:19682", "tcp:19592")


class CodingFailure(Exception):
    """Public error code, independent of provider and device messages."""


def require(condition, code):
    if not condition:
        raise CodingFailure(code)


def wait_page(device, expected):
    # Production phones expose application missions through -l. Their -a can be empty.
    pattern = (r"main name \[EntryAbility\]\s+bundle name \[" + re.escape(probe["BUNDLE"])
               + r"\]\s+ability type \[PAGE\]\s+state #([A-Z]+)")
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        match = re.search(pattern, device.hdc("shell", "aa", "dump", "-l"))
        if match and match[1] == expected:
            return
        time.sleep(0.25)
    raise CodingFailure("page-state")


def forward(device):
    require(PORT[0] not in device.hdc("fport", "ls"), "busy-port")
    require("Forwardport result:OK" in device.hdc("fport", *PORT), "forward-failed")


def check_project(device, folder, expected, runs):
    files = {"pages.cjs": expected, "test.cjs": TEST}
    if runs:
        files["runs.txt"] = "run\n" * runs
    conditions = ["test -f .owner && test ! -L .owner", f'test "$(ls -A | wc -l)" -eq {len(files)+1}']
    for name, data in files.items():
        digest = hashlib.sha256(data.encode()).hexdigest()
        conditions.append(f'test -f {name} && test ! -L {name} && sha256sum {name} | grep -q "^{digest} "')
    check = " && ".join(conditions)
    require(device.app(f"test ! -L {folder} && cd {folder} && {check} && echo INTACT") == "INTACT",
            "project-mismatch")


@contextmanager
def project(device, evidence):
    folder = "alpine/workspace-native/coding-" + uuid.uuid4().hex
    owner = uuid.uuid4().hex
    wid = sid = None
    evidence["fixtureCleanupOk"] = False
    require(device.app(f"mkdir {folder} && cd {folder} && echo {owner} > .owner && echo CREATED") == "CREATED",
            "project-create")
    try:
        for name, data in (("pages.cjs", ORIGINAL), ("test.cjs", TEST)):
            payload = base64.b64encode(data.encode()).decode()
            require(device.app(f"cd {folder} && echo {payload} | base64 -d > {name} && echo OK") == "OK",
                    "project-seed")
        check_project(device, folder, ORIGINAL, 0)
        created = device.rpc("workspace/create", {"request": {"path": probe["FILES"] + "/" + folder}})
        require(created.get("created"), "workspace-create")
        wid = created["workspace"]["workspaceId"]
        sid = device.rpc("session/create", {"request": {"workspaceId": wid}})["sessionId"]
        yield folder, sid
    finally:
        if sid:
            archived = device.rpc("workspace/archiveSession", {"request": {"sessionId": sid, "stopActivity": True}})
            require(sid in archived["archivedSessionIds"], "session-archive")
        if wid:
            require(device.rpc("workspace/delete", {"request": {"workspaceId": wid}})["deleted"], "workspace-remove")
        removed = device.app(f"test ! -L {folder} && test ! -L {folder}/.owner && "
                             f' test "$(cat {folder}/.owner)" = {owner} && rm -rf {folder} && '
                             f"test ! -e {folder} && echo REMOVED")
        require(removed == "REMOVED", "project-remove")
        evidence["fixtureCleanupOk"] = True


def check_diff(device, sid, rows, before, after):
    changes = [r for r in rows if r["type"] == "workspace/changes"]
    require(len(changes) == 1, "changes-count")
    def get(route):
        query = urllib.parse.urlencode({"sessionId": sid, "seq": changes[0]["seq"], "index": 0})
        req = urllib.request.Request(device.url + "/api/changes." + route + "?" + query,
                                     headers={"Host": probe["HOST_HEADER"], "Cookie": device.cookie()})
        with device.opener.open(req, timeout=20) as response:
            return json.load(response)
    summary, diff = get("summary"), get("diff")
    require(len(summary["files"]) == summary["total"] == 1 and summary["added"] == summary["deleted"] == 1,
            "diff-summary")
    lines = [line for hunk in diff["hunks"] for line in hunk["lines"]]
    require(diff["kind"] == "text" and diff["path"].split("/")[-1] == "pages.cjs"
            and lines == ["-" + before.strip(), "+" + after.strip()], "diff-content")


def matching_request(frame, sid, rows):
    if frame.get("event") != "approval/request" or frame.get("agentId") != sid:
        return False
    request = frame.get("request") or {}
    calls = [r["data"] for r in rows if r["type"] == "tool/call"]
    if len(calls) != 1 or request.get("toolName") != "bash":
        return False
    call = calls[0]
    return (call["name"] == "bash" and call["callId"] and request.get("callId") == call["callId"]
            and json.loads(call["arguments"]) == REQUEST)


def answer(device, sid, folder, stream, decision, receipt):
    client, frames = stream

    def poll(rows):
        while True:
            try:
                frame = frames.get_nowait()
            except queue.Empty:
                return
            require(isinstance(frame, dict) and frame.get("type") != "error", "approval-stream")
            if frame.get("type") != "waterfall":
                continue
            outcome = {"kind": "next"}
            if frame.get("agentId") == sid and frame.get("event") == "approval/request":
                # The event may have arrived just after the last session/events read.
                latest = probe["events"](device, sid)
                start = max(r["seq"] for r in latest if r["type"] == "turn/start")
                require(not receipt and matching_request(frame, sid, [r for r in latest if r["seq"] > start]),
                        "unexpected-approval")
                check_project(device, folder, FIXED, 0)
                outcome = {"kind": "result", "value": decision}
                receipt.append(frame["request"]["callId"])
            device.rpc("$events/result", {"clientId": client, "eventId": frame["eventId"], "outcome": outcome})
    return poll


def exercise(device, sid, folder, evidence):
    def policies(events):
        return [(r["seq"], r["type"], r["data"].get("mode", r["data"].get("policy")))
                for r in events if r["type"] in ("sandbox/mode", "approval/policy")]

    initial = policies(probe["events"](device, sid))
    require([(key, value) for _, key, value in initial] ==
            [("sandbox/mode", "workspace-write"), ("approval/policy", "ask")], "unexpected-default")
    evidence["initialPolicy"] = initial

    def interrupt(rows):
        if evidence.get("reconnected") or not any(r["type"] == "turn/start" for r in rows):
            return
        require(not any(r["type"] == "turn/end" for r in rows), "turn-already-completed")
        wait_page(device, "FOREGROUND")
        device.hdc("shell", "uitest", "uiInput", "keyEvent", "Home")
        try:
            wait_page(device, "BACKGROUND")
            device.hdc("fport", "rm", *PORT)
            require(PORT[0] not in device.hdc("fport", "ls"), "forward-still-live")
            time.sleep(2)
        finally:
            device.hdc("shell", "aa", "start", "-a", "EntryAbility", "-b", probe["BUNDLE"])
            if PORT[0] not in device.hdc("fport", "ls"):
                forward(device)
        wait_page(device, "FOREGROUND")
        require(device.ready(), "host-not-restored")
        evidence["reconnected"] = True

    def turn(stage, instruction, on_poll=None):
        evidence["stage"] = stage
        started = time.monotonic()
        calls, results, rows = probe["prompt"](device, sid, instruction, timeout=140, on_poll=on_poll)
        names = [c["name"] if c["name"] in ("read", "edit", "bash") else "other" for c in calls]
        evidence["toolCalls"][stage] = names
        evidence["durationMs"][stage] = round((time.monotonic() - started) * 1000)
        process = device.hdc("shell", "ps -A -o RSS,NAME | grep ' " + probe["BUNDLE"] + "$'")
        rss = [int(line.split()[0]) for line in process.splitlines()
               if len(line.split()) == 2 and line.split()[0].isdigit() and line.split()[1] == probe["BUNDLE"]]
        if rss:
            evidence.setdefault("rssKiB", {})[stage] = max(rss)
        for row in rows:
            if row["type"] == "assistant/message":
                usage = row["data"].get("usage") or {}
                for key in ("inputTokens", "outputTokens"):
                    if isinstance(usage.get(key), int):
                        evidence["tokens"][key] = evidence["tokens"].get(key, 0) + usage[key]
        # DSH also represents injected context as user/message. Count the submitted prompt.
        messages = [item.get("text", "") for row in rows if row["type"] == "user/message"
                    for item in row["data"]["content"] if item.get("type") == "text"]
        require(sum(t.startswith("ACCEPTANCE") and t.endswith(instruction) for t in messages) == 1,
                "duplicate-or-missing-prompt")
        require([r["type"] for r in rows if r["type"] in ("turn/start", "turn/end")] ==
                ["turn/start", "turn/end"], "duplicate-or-missing-turn")
        require([c["callId"] for c in calls] == [r["toolCallId"] for r in results], "missing-result")
        return calls, results, rows

    calls, results, rows = turn("edit", "用 read 读取当前项目 pages.cjs，然后用 edit 只修改舍入函数名，"
                                "修复最后一页不足一页时页数错误。不要调用其他工具，不要运行命令，完成后停下。", interrupt)
    require(evidence.get("reconnected") and [c["name"] for c in calls] == ["read", "edit"]
            and all(r["isError"] is False for r in results), "read-edit")
    check_project(device, folder, FIXED, 0)
    check_diff(device, sid, rows, ORIGINAL, FIXED)
    evidence["diffVerified"] = True

    for stage, decision in (("default", None), ("reject", "rejected"), ("approve", "allowed-once"),
                            ("after", None)):
        args = REQUEST if decision else ARGS
        instruction = ("Actually call bash exactly once with precisely " + json.dumps(args, ensure_ascii=False) +
                       ". This is a separate test request. Do not retry or use other tools. Report the result and stop.")
        if decision:
            receipt = []
            with approval_events(device) as stream:
                calls, results, rows = turn(stage, instruction, answer(device, sid, folder, stream, decision, receipt))
            asked = [r["data"] for r in rows if r["type"] == "approval/asked"]
            decided = [r["data"] for r in rows if r["type"] == "approval/decided"]
            require(len(asked) == len(decided) == 1 and receipt == [asked[0]["callId"]] == [calls[0]["callId"]]
                    and asked[0]["id"] == decided[0]["id"] and decided[0]["outcome"] == decision, "approval-audit")
        else:
            calls, results, rows = turn(stage, instruction)
            require(not any(r["type"] == "approval/asked" for r in rows), "unexpected-escalation")
        require(len(calls) == 1 and calls[0]["name"] == "bash" and json.loads(calls[0]["arguments"]) == args,
                "unexpected-command")
        text = probe["texts"](results)
        if stage == "approve":
            report = {}
            probe["record_probe_result"](report, COMMAND, calls, results)
            require(report["ok"] and text.splitlines().count("PAGINATION_TEST_OK") == 1, "test-failed")
            evidence["resultText"] = "PAGINATION_TEST_OK\nCODING_DONE"
            evidence["exits"] = report["exits"]
        elif stage == "reject":
            require(results[0]["isError"] and "reject" in text.lower(), "rejection-not-enforced")
        else:
            require(results[0]["isError"] and all(s in text for s in
                    ("workspace-write", "命令未执行", "一次授权", "sandbox_permissions")), "workspace-denial")
        check_project(device, folder, FIXED, int(stage in ("approve", "after")))
        evidence[stage + "Verified"] = True

    calls, results, rows = turn("undo", "请用 read 读取 pages.cjs，然后用 edit 撤销刚才的修改，"
                                "把 Math.ceil 还原为 Math.floor。不要运行命令或使用其他工具。")
    require([c["name"] for c in calls] == ["read", "edit"] and all(r["isError"] is False for r in results),
            "reverse-edit")
    check_project(device, folder, ORIGINAL, 1)
    check_diff(device, sid, rows, FIXED, ORIGINAL)
    evidence["reverseEditVerified"] = True
    events = probe["events"](device, sid)
    require(policies(events) == initial, "policy-switch")
    evidence["finalPolicy"] = initial
    require(sum(r["type"] == "turn/end" for r in events) == 6, "turn-count")
    evidence["stage"] = "cleanup"


def run(device, output):
    evidence = {"ok": False, "stage": "preflight", "toolCalls": {}, "tokens": {}, "durationMs": {},
                "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                "checkedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    started = time.monotonic()
    try:
        require(lab["detect"](device.target) == device.target, "not-usb")
        info = lab["status"](device.target)
        require(not info["screenLocked"], "screen-locked")
        evidence.update(versionCode=info["versionCode"], versionName=info["versionName"], selfBuild=device.self_build())
        forward(device)
        try:
            require(device.ready(), "host-not-ready")
            model = device.rpc("session/modelCatalog", {})["default"]
            require(model.get("provider") == "deepseek-account" and model.get("model") == "deepseek-flash",
                    "cloud-default-required")
            evidence["model"] = "deepseek-flash"
            with project(device, evidence) as (folder, sid):
                probe["select_default_model"](device, sid, model)
                exercise(device, sid, folder, evidence)
        finally:
            device.hdc("fport", "rm", *PORT)
            require(PORT[0] not in device.hdc("fport", "ls"), "port-cleanup")
        evidence.update(ok=True, stage="complete")
    except probe["ProbeTurnError"] as error:
        evidence["turnFailure"] = error.details
    except Exception as error:
        # Never save untrusted tool payloads, RPC errors, or device/account identifiers.
        evidence["error"] = str(error) if isinstance(error, CodingFailure) else type(error).__name__
    finally:
        evidence["elapsedSec"] = round(time.monotonic() - started, 2)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
        print(json.dumps(evidence, ensure_ascii=False))
    return evidence["ok"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    raise SystemExit(0 if run(probe["Device"](options.target, 19682), options.output) else 1)
