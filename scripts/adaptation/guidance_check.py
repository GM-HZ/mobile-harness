#!/usr/bin/env python3
"""G1: check project guidance routes without running documented commands."""
import json
import re
import sys
from pathlib import Path

import upgrade_check

ROOT = Path(__file__).resolve().parents[2]
MODULES = (
    "packages/dsh-host", "runtime/harmonyos/compat", "runtime/harmonyos/native",
    "runtime/harmonyos/packaging", "apps/harmonyos", "tests/smoke", "gates", "patches",
)
SECTIONS = {
    "AGENTS.md": ["完成定义"],
    "docs/AGENTS.md": ["文档分层", "写作规则", "文档验证"],
    "docs/architecture/framework.md": ["分层", "所有权", "硬性不变量", "改动落点", "门禁", "已知边界"],
    upgrade_check.MATRIX: ["能力矩阵", "新增功能的落点", "待办优先级"],
    upgrade_check.GUIDE: ["固定基线", "更新适配", "特性变更记录", "验收与回退"],
    **{f"{module}/AGENTS.md": ["规则"] for module in MODULES},
}
# Compare resolved repository paths, not link labels or incidental mentions.
INDEXES = {
    "AGENTS.md": {
        upgrade_check.GUIDE,
        "docs/architecture/framework.md", "docs/architecture/feature-roadmap.md",
        "runtime/harmonyos/packaging/AGENTS.md", "gates/AGENTS.md", "gates/README.md",
    },
    "docs/architecture/README.md": {
        upgrade_check.GUIDE, upgrade_check.HISTORY,
        "AGENTS.md", "docs/AGENTS.md", "docs/architecture/framework.md",
        "docs/architecture/feature-roadmap.md", "docs/architecture/compat-layer.md",
        "docs/architecture/release-runbook.md", "docs/architecture/seams/README.md",
        "docs/work/2026-11-20-architecture-delivery.md",
    },
    upgrade_check.GUIDE: {upgrade_check.MATRIX, upgrade_check.HISTORY, "gates/README.md"},
    upgrade_check.MATRIX: {upgrade_check.GUIDE, upgrade_check.HISTORY},
    upgrade_check.HISTORY: {upgrade_check.MATRIX, upgrade_check.GUIDE},
}


def check_links(root, name, text):
    targets = set()
    # Guidance uses inline Markdown links. Exclude external and fragment-only URLs.
    for url in re.findall(r'\[[^\]\n]*\]\(([^)\s]+)\)', text):
        local = url.split("#", 1)[0]
        if not local or re.match(r"^[a-zA-Z][\w+.-]*:|^//", local):
            continue
        path = (root / name).parent.joinpath(local).resolve()
        if not path.is_relative_to(root) or not path.exists():
            yield f"{name}: invalid local link {url}"
        else:
            targets.add(path.relative_to(root).as_posix())
    for missing in sorted(INDEXES.get(name, set()) - targets):
        yield f"{name}: missing link to {missing}"


def csv_option(flags, option):
    index = flags.index(option) + 1
    return set(flags[index].split(",")) if index < len(flags) else set()


def check_gate_examples(name, text, tiers):
    # --only silently ignores unknown IDs if any other requested ID exists.
    acceptance = False
    for args in re.findall(r"python3 gates/run\.py ([^\n`#]+)", text):
        flags = args.split()
        if "--tier" not in flags:
            continue
        names = csv_option(flags, "--tier")
        if not names or not names <= tiers.keys():
            yield f"{name}: unknown or missing gate tier in {args}"
            continue
        if "--only" in flags:
            choice = csv_option(flags, "--only")
            ids = {entry["id"] for tier in names for entry in tiers[tier]["entries"]}
            if not choice or not choice <= ids:
                yield f"{name}: invalid gate selection in {args}"
        elif names == {"G0", "G1"} and {"--record", "--fail-on-skip"} <= set(flags):
            acceptance = True
    if name == "AGENTS.md" and not acceptance:
        yield "AGENTS.md: missing G0/G1 command with --record and --fail-on-skip"


def main():
    failures = []
    files = set(SECTIONS) | set(INDEXES) | {
        "gates/README.md", "docs/architecture/seams/README.md", "docs/architecture/release-runbook.md",
    }
    registry = json.loads((ROOT / "gates/registry.json").read_text())
    try:
        upgrade_check.check(ROOT, registry)
    except (ValueError, OSError, KeyError) as error:
        failures.append(f"upgrade checklist: {error}")
    for name in sorted(files):
        path = ROOT / name
        if not path.is_file():
            failures.append(f"missing guidance file: {name}")
            continue
        text = path.read_text()
        if path.stat().st_size < 200:
            failures.append(f"guidance file too small: {name}")
        headings = re.findall(r"^##[ \t]+(.+)$", text, re.MULTILINE)
        for section in SECTIONS.get(name, []):
            if not any(section in heading for heading in headings):
                failures.append(f"{name}: missing section {section!r}")
        failures.extend(check_links(ROOT, name, text))
        failures.extend(check_gate_examples(name, text, registry["tiers"]))
    if failures:
        for failure in failures:
            print("FAIL", failure, file=sys.stderr)
        return 1
    print(f"G1 guidance docs OK: {len(files)} files, links, gate examples and upgrade checklist")
    return 0


if __name__ == "__main__":
    sys.exit(main())
