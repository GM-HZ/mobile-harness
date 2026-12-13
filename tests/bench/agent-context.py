"""Offline replay of guidance failures. Run from a trusted checkout, no device or model."""
import contextlib
import io
import json
from pathlib import Path
import re
import shlex
import sys
from unittest.mock import patch

ROOT = Path.cwd().resolve()
sys.path.insert(0, str(ROOT / "scripts/adaptation"))
import device_lab
import guidance_check
import upgrade_check


def check_mutation(name, transform):
    """Exercise the real checker with a single in-memory documentation edit."""
    original = Path.read_text
    path = ROOT / name
    content = original(path)
    changed = transform(content)
    if content == changed:
        raise ValueError(f"Fixture did not change {name}")

    def read(target, *args, **kwargs):
        return changed if target == path else original(target, *args, **kwargs)

    with patch.object(Path, "read_text", read), contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(io.StringIO()):
        return guidance_check.main()


def verify_example():
    """Pass the published arguments to argparse, stopping before USB discovery."""
    docs = [ROOT / name for name in ("AGENTS.md", "gates/README.md")]
    commands = [line for path in docs for line in path.read_text().splitlines()
                if line.startswith("python3 scripts/adaptation/device_lab.py ") and "--suite verify" in line]
    if not commands:
        return False
    for command in commands:
        argv = shlex.split(command, comments=True)[1:]
        with patch.object(sys, "argv", argv), patch.object(device_lab, "detect", return_value=None) as detect, \
                contextlib.redirect_stderr(io.StringIO()):
            try:
                device_lab.main()
            except SystemExit:
                return False
            if not detect.called:
                return False
    return True


def main():
    index = "docs/architecture/README.md"
    matrix, history = upgrade_check.MATRIX, upgrade_check.HISTORY
    targets = {(ROOT / index).parent.joinpath(url).resolve()
               for url in re.findall(r"\]\(([^)]+)\)", (ROOT / index).read_text())}
    results = {
        "index_reaches_both_rules": {ROOT / "AGENTS.md", ROOT / "docs/AGENTS.md"} <= targets,
        "verify_arguments_parse": verify_example(),
        "accept_valid_selection": check_mutation("gates/README.md", lambda s: s +
            "\npython3 gates/run.py --tier G1 --only host-syntax,host-regressions\n") == 0,
        "reject_unknown_id_among_valid": check_mutation("gates/README.md", lambda s: s +
            "\npython3 gates/run.py --tier G1 --only host-syntax,missing-gate\n") == 1,
        "reject_missing_module_heading": check_mutation("patches/AGENTS.md",
            lambda s: s.replace("## 规则", "规则")) == 1,
        "reject_body_as_heading": check_mutation("docs/AGENTS.md",
            lambda s: s.replace("## 写作规则", "写作规则")) == 1,
        "reject_misdirected_index": check_mutation(index,
            lambda s: s.replace("](release-runbook.md)", "](framework.md)")) == 1,
        "reject_dead_link": check_mutation("docs/AGENTS.md",
            lambda s: s + "\n[入口](missing-guide.md)\n") == 1,
        "reject_missing_ledger_flag": check_mutation("AGENTS.md",
            lambda s: s.replace("--record", "")) == 1,
        "reject_deleted_feature": check_mutation(matrix,
            lambda s: re.sub(r"^\| host \|.*\n", "", s, count=1, flags=re.M)) == 1,
        "reject_unrecorded_feature": check_mutation(matrix, lambda s: s.replace(
            "| host |", "| extra | 临时项 | 🔶 | self | 检查 | 人工 |\n| host |", 1)) == 1,
        "reject_unknown_feature_gate": check_mutation(matrix,
            lambda s: s.replace("| host-modules ", "| missing-gate host-modules ", 1)) == 1,
        "reject_missing_decision": check_mutation(history,
            lambda s: s.replace("| 移除 | zip-guide zip-target ", "| 移除 | zip-target ", 1)) == 1,
        "reject_repeated_decision": check_mutation(history,
            lambda s: s.replace("| 新增 | node-build |", "| 新增 | node-build node-build |", 1)) == 1,
        "reject_silent_thaw": check_mutation(history,
            lambda s: s.replace("| 冻结 | local-inference |", "| 保留 | local-inference |", 1)) == 1,
        "reject_stale_upgrade_version": check_mutation("versions.lock.json",
            lambda s: json.dumps({**json.loads(s), "dshRelease": "unrecorded"})) == 1,
    }
    print(json.dumps(results, indent=2))
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
