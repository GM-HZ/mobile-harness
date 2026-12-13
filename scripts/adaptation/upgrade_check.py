"""Check the current feature matrix and replay DSH upgrade decisions offline."""
import argparse
from collections import Counter
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MATRIX = "docs/architecture/feature-roadmap.md"
HISTORY = "docs/work/dsh-upgrades.md"
GUIDE = "docs/architecture/upstream-upgrade.md"
ACTIONS = {"新增", "保留", "调整", "缩减", "上游接管", "移除", "冻结", "解冻"}


def rows(text, header):
    """Read a single simple Markdown table, without interpreting prose or links."""
    if text.count(header) != 1:
        raise ValueError(f"expected one table starting with {header}")
    lines = text.split(header, 1)[1].splitlines()
    if len(lines) < 3 or lines[1].count("---") != header.count("|") - 1:
        raise ValueError(f"invalid table after {header}")
    for line in lines[2:]:
        if not line.strip():
            break
        cells = [s.strip() for s in line.split("|")]
        if len(cells) != header.count("|") + 1 or cells[0] or cells[-1] or not all(cells[1:-1]):
            raise ValueError(f"invalid or empty cell: {line[:80]}")
        yield cells[1:-1]


def matrix(text, gates):
    result = {}
    for key, name, status, scope, behavior, checks in rows(text, "| ID | 能力 | 状态 | 适用范围 | 升级后须核对的行为与边界 | 验收入口 |"):
        if not re.fullmatch("[a-z][a-z0-9-]*", key) or key in result:
            raise ValueError(f"invalid or duplicate feature ID: {key}")
        if status not in {"✅", "🔶", "❌", "⏸"} or (checks == "—" and status not in {"❌", "⏸"}):
            raise ValueError(f"{key}: invalid status or missing acceptance path")
        unknown = set(checks.split()) - gates - {"人工"}
        if checks != "—" and unknown:
            raise ValueError(f"{key}: unknown gate(s) {sorted(unknown)}")
        result[key] = (name, status, scope, behavior, checks)
    return result


def replay(text):
    versions = {}
    active, seen, frozen = set(), set(), set()
    for section in re.split(r"^## ", text, flags=re.M)[1:]:
        title, _, body = section.partition("\n")
        match = re.fullmatch(r"(\S+) · DSH (\S+)", title)
        if not match or title in versions:
            raise ValueError(f"invalid or duplicate upgrade heading: {title}")
        decisions = {}
        for action, keys, _, _ in rows(body, "| 处置 | ID | 依据与行为 | 核验或缺口 |"):
            if action not in (ACTIONS if versions else {"基线"}):
                raise ValueError(f"{title}: unknown decision {action}")
            for key in keys.split():
                if not re.fullmatch("[a-z][a-z0-9-]*", key):
                    raise ValueError(f"{title}: invalid feature ID {key}")
                if key in decisions:
                    raise ValueError(f"{title}: duplicate decision for {key}")
                if action in {"新增", "基线"}:
                    if key in seen:
                        raise ValueError(f"{title}: reused feature ID {key}")
                elif key not in active:
                    raise ValueError(f"{title}: unknown previous ID {key}")
                if (key in frozen and action not in {"冻结", "解冻", "移除"}) or (action == "解冻" and key not in frozen):
                    raise ValueError(f"{title}: incorrect freeze transition for {key}")
                decisions[key] = action
        missing = active - decisions.keys()
        if missing or not decisions:
            raise ValueError(f"{title}: missing decisions {sorted(missing)}")
        seen.update(decisions)
        active = {k for k, v in decisions.items() if v != "移除"}
        frozen = {k for k, v in decisions.items() if v == "冻结"}
        versions[title] = (match[2], decisions, body.strip())
    if not versions:
        raise ValueError("missing upgrade baseline")
    return versions, active


def gate_ids(registry):
    return {item["id"] for tier in registry["tiers"].values() for item in tier["entries"]}


def check(root, registry):
    current = matrix((root / MATRIX).read_text(), gate_ids(registry))
    versions, active = replay((root / HISTORY).read_text())
    release, decisions, _ = versions[next(reversed(versions))]
    if active != current.keys():
        raise ValueError(f"matrix missing {sorted(active - current.keys())}, unrecorded {sorted(current.keys() - active)}")
    for key, (_, status, scope, _, _) in current.items():
        if (scope == "冻结") != (decisions[key] == "冻结") or (scope == "冻结" and status != "⏸"):
            raise ValueError(f"{key}: freeze decision disagrees with matrix")
    pins = json.loads((root / "versions.lock.json").read_text())
    lock = root / pins["npmLock"]["path"]
    npm = json.loads(lock.read_text())["packages"]["node_modules/@deepseek-ai/dsh"]["version"]
    direct = json.loads(lock.with_name("package.json").read_text())["dependencies"]["@deepseek-ai/dsh"]
    if not release == pins["dshRelease"] == npm == direct:
        raise ValueError(f"DSH mismatch: history={release} pin={pins['dshRelease']} npm={npm} direct={direct}")
    return current, versions


def compare(base, registry, current, versions):
    """Explicit base only. Normal G1 also works on a shallow checkout."""
    sha = subprocess.check_output(["git", "rev-parse", "--verify", "--end-of-options", base + "^{commit}"],
                                  cwd=ROOT, text=True).strip()

    def previous(path):
        return subprocess.check_output(["git", "show", f"{sha}:{path}"], cwd=ROOT, text=True)

    previous_release = json.loads(previous("versions.lock.json"))["dshRelease"]
    last = list(versions.values())
    if len(last) < 2 or previous_release != last[-2][0]:
        raise ValueError(f"{base}: expected the preceding DSH release, found {previous_release}")
    old_registry = json.loads(previous("gates/registry.json"))
    _, decisions, body = last[-1]
    if subprocess.check_output(["git", "ls-tree", sha, "--", HISTORY], cwd=ROOT):
        old_versions, _ = replay(previous(HISTORY))
        if list(old_versions.items()) != list(versions.items())[:-1]:
            raise ValueError("append one upgrade after the base history without rewriting previous decisions")
        old_matrix = matrix(previous(MATRIX), gate_ids(old_registry))
        for key, action in decisions.items():
            if action == "保留" and old_matrix.get(key) != current.get(key):
                raise ValueError(f"{key}: matrix changed, review the retention decision")
    elif len(last) != 2:
        raise ValueError("missing upgrade history at base")

    series = "patches/series.json"
    old_patches = {p["file"] for p in json.loads(previous(series))["patches"]}
    new_patches = {p["file"] for p in json.loads((ROOT / series).read_text())["patches"]}
    for label, old, new in [("patches", old_patches, new_patches),
                            ("gates", gate_ids(old_registry), gate_ids(registry))]:
        print(f"{label}: added {sorted(new - old)}, removed {sorted(old - new)}")
        missing = (old ^ new) - set(re.findall(r"`([^`\n]+)`", body))
        if missing:
            raise ValueError(f"unrecorded {label}: {sorted(missing)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", help="compare the latest upgrade against its previous Git commit or tag")
    args = parser.parse_args()
    try:
        registry = json.loads((ROOT / "gates/registry.json").read_text())
        current, versions = check(ROOT, registry)
        if args.base:
            compare(args.base, registry, current, versions)
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    title = next(reversed(versions))
    counts = Counter(versions[title][1].values())
    print(f"Upgrade checklist OK: {title}, {len(current)} features")
    print("、".join(f"{action} {count}" for action, count in counts.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
