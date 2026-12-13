"""Opt-in G3 for a quiet Mate 60. Four cloud turns, Home, reconnect, then a completed-session restart."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import time
import uuid

coding = runpy.run_path(str(Path(__file__).with_name("mate60-coding.py")))
probe, lab, require = (coding[key] for key in ("probe", "lab", "require"))
PORT = ("tcp:19687", "tcp:19592")


def processes(device):
    rows = device.hdc("shell", "ps -A -o PID,PPID,RSS,NAME | grep -F " + lab["BUNDLE"])
    return {pid: (parent, int(rss), name) for pid, parent, rss, name in map(str.split, rows.splitlines())
            if name in (lab["BUNDLE"], lab["BUNDLE"] + ":render")}


def memory(device, evidence, stage):
    group = processes(device)
    samples = []
    for pid, (parent, rss, name) in group.items():
        role = "render" if name.endswith(":render") else "child" if parent in group else "host"
        dump = device.hdc("shell", "hidumper --mem " + pid)
        total = re.search(r"^\s*Total\s+(\d+)\b", dump, re.M)
        if total:
            samples.append({"role": role, "rssKiB": rss, "pssKiB": int(total[1])})
    evidence["memory"][stage] = samples
    require(any(r["role"] == "host" for r in samples), "missing-host-pss")


def lifecycle_signals(device, pid):
    # Never persist raw logs, wall clock timestamps or process identifiers.
    messages = {key: "turn delay " + key for key in ("granted", "released", "already expired", "unavailable")}
    messages.update(webTrim="web cache trim requested", webTrimFailed="web cache trim unavailable")
    seen = {key: set() for key in messages}
    for line in device.hdc("shell", "hilog -x -T DSHClient").splitlines():
        parts = line.split()
        if len(parts) > 3 and parts[2] == pid:
            for key, marker in messages.items():
                if marker in line:
                    seen[key].add(tuple(parts[:2]))
    return seen


def signal_delta(before, after):
    return {key: len(events - before[key]) for key, events in after.items()}


def host(device):
    group = processes(device)
    return next(pid for pid, (parent, _, name) in group.items() if name == lab["BUNDLE"] and parent not in group)


def idle(device):
    require(device.ready(), "host-unavailable")
    sessions = device.rpc("session/list", {"_request": {}})["items"]
    require(not any(s["running"] for s in sessions), "another-session-running")


def attach(device):
    require(PORT[0] not in device.hdc("fport", "ls"), "busy-port")
    require("Forwardport result:OK" in device.hdc("fport", *PORT), "forward-failed")


def reply_text(rows):
    # A reasoning block also has a text field, but is not the visible reply.
    return "\n".join(item["text"] for row in rows if row["type"] == "assistant/message"
                     for item in row["data"]["message"]["content"] if item.get("type") == "text").strip()


def check_recall(calls, rows, marker):
    answer = reply_text(rows)
    require(not calls and answer == marker, "recall")


def exercise(device, folder, sid, evidence):
    initial = host(device)
    marker = "MH" + uuid.uuid4().hex[:10].upper()

    def chat(stage, instruction):
        evidence["stage"] = stage
        calls, _, rows = probe["prompt"](device, sid, instruction, timeout=140)
        check_recall(calls, rows, marker)
        evidence[stage] = True

    chat("chat", f"Remember the exact code {marker}. Reply only with that code. Do not call any tools.")
    memory(device, evidence, "chat")
    prior = probe["events"](device, sid)

    def background(rows):
        if evidence.get("hostRetained") or not any(r["type"] == "turn/start" for r in rows):
            return
        require(not any(r["type"] == "turn/end" for r in rows), "turn-already-completed")
        coding["wait_page"](device, "FOREGROUND")
        signals = lifecycle_signals(device, initial)
        observed = {k: set() for k in signals}
        device.hdc("shell", "uitest", "uiInput", "keyEvent", "Home")
        try:
            coding["wait_page"](device, "BACKGROUND")
            device.hdc("fport", "rm", *PORT)
            require(PORT[0] not in device.hdc("fport", "ls"), "still-connected")
            # device_lab.status launches the app. Only query the system mission while away.
            started = time.monotonic()
            for t in (3, 10, 18, 28, 30):
                time.sleep(max(0, started + t - time.monotonic()))
                coding["wait_page"](device, "BACKGROUND")
                evidence["backgroundSamplesSec"].append(round(time.monotonic() - started, 1))
                if t in (3, 10, 28):
                    for k, events in lifecycle_signals(device, initial).items():
                        observed[k].update(events)
            digest = device.app("sha256sum " + folder + "/pages.cjs").split()[0]
            evidence["ranBeforeResume"] = digest == hashlib.sha256(coding["FIXED"].encode()).hexdigest()
            memory(device, evidence, "background")
        finally:
            start = time.monotonic()
            try:
                device.hdc("shell", "aa", "start", "-a", "EntryAbility", "-b", lab["BUNDLE"])
            finally:
                if PORT[0] not in device.hdc("fport", "ls"):
                    attach(device)
        coding["wait_page"](device, "FOREGROUND")
        evidence["resumeWithBridgeMs"] = round((time.monotonic() - start) * 1000)
        require(device.ready() and host(device) == initial, "host-not-retained")
        evidence["hostRetained"] = True
        for k, events in lifecycle_signals(device, initial).items():
            observed[k].update(events)
        counts = signal_delta(signals, observed)
        evidence["webTrim"] = {"requested": counts.pop("webTrim"), "failed": counts.pop("webTrimFailed")}
        evidence["turnDelay"] = counts

    evidence["stage"] = "edit"
    calls, results, rows = probe["prompt"](device, sid,
        "项目根目录已有 pages.cjs。直接用一次 read 读取 pages.cjs，然后用一次 edit 只修改舍入函数名，修复最后一页不足一页时页数错误。"
        "路径已知，不要查找文件、调用其他工具或运行命令，完成后仅回复 DAILY_DONE。", timeout=180, on_poll=background)
    evidence["toolCalls"] = [c["name"] if c["name"] in ("read", "edit") else "other" for c in calls]
    evidence["turnEnds"] = sum(r["type"] == "turn/end" for r in rows)
    require(evidence.get("hostRetained") and evidence["turnEnds"] == 1 and evidence["toolCalls"] == ["read", "edit"]
            and [r["toolCallId"] for r in results] == [c["callId"] for c in calls]
            and all(r["isError"] is False for r in results), "edit-once")
    require("DAILY_DONE" in reply_text(rows), "missing-completion")
    evidence["resultText"] = "DAILY_DONE"
    require(probe["events"](device, sid)[:len(prior)] == prior, "lost-history")
    coding["check_project"](device, folder, coding["FIXED"], 0)
    coding["check_diff"](device, sid, rows, coding["ORIGINAL"], coding["FIXED"])
    evidence["diffVerified"] = True
    recall = "Return only the exact code from my first message. No tools."
    chat("recall", recall)
    memory(device, evidence, "return")
    before = probe["events"](device, sid)
    evidence["stage"] = "restart"
    coding["wait_page"](device, "FOREGROUND")
    idle(device)
    device.hdc("shell", "aa", "force-stop", lab["BUNDLE"])
    try:
        time.sleep(1)
    finally:
        device.hdc("shell", "aa", "start", "-a", "EntryAbility", "-b", lab["BUNDLE"])
    idle(device)
    require(host(device) != initial and probe["events"](device, sid)[:len(before)] == before, "restart-history")
    evidence["journalRetained"] = True
    chat("restartRecall", recall)
    coding["check_project"](device, folder, coding["FIXED"], 0)


def run(device, output):
    evidence = {"ok": False, "stage": "preflight", "backgroundSamplesSec": [], "memory": {},
                "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()}
    try:
        require(lab["detect"](device.target) == device.target and
                device.hdc("shell", "param get const.product.model") == "BRA-AL00", "mate60-usb")
        status = lab["status"](device.target)
        require(not status["screenLocked"] and device.self_build(), "unlocked-self-required")
        evidence.update(versionCode=status["versionCode"], versionName=status["versionName"], selfBuild=True)
        evidence["optIn"] = '"enabled":true' in device.app("cat background-enabled.json 2>/dev/null")
        attach(device)
        try:
            idle(device)
            model = device.rpc("models/catalog", {})["default"]
            require(model.get("provider") == "deepseek-account" and model.get("model") == "deepseek-flash",
                    "cloud-default-required")
            memory(device, evidence, "idle")
            with coding["project"](device, evidence) as (folder, sid):
                probe["select_default_model"](device, sid, model)
                exercise(device, folder, sid, evidence)
        finally:
            device.hdc("fport", "rm", *PORT)
            require(PORT[0] not in device.hdc("fport", "ls"), "port-cleanup")
        evidence.update(ok=True, stage="complete")
    except probe["ProbeTurnError"] as error:
        evidence["turnFailure"] = error.details
    except Exception as error:
        evidence["error"] = str(error) if isinstance(error, coding["CodingFailure"]) else type(error).__name__
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(evidence, indent=2) + "\n")
    print("daily", evidence["stage"], evidence["ok"])
    return evidence["ok"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(0 if run(probe["Device"](args.target, 19687), args.output) else 1)
