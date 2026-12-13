#!/usr/bin/env python3
"""G4 tag/release gate: the release evidence for the commit must exist and be green.

    python3 scripts/adaptation/release_gate.py --version 0.4.69 [--commit <sha>]
"""
import argparse
import hashlib
import re
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "docs/evidence/release"


def check_artifact(label, artifact, folder):
    size = artifact.get("bytes")
    digest = artifact.get("sha256")
    name = artifact.get("file")
    if type(size) is not int or size <= 0 or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        return [f"{label} invalid size or SHA-256"]
    if not isinstance(name, str) or Path(name).name != name or name in ("", ".", ".."):
        return [f"{label} invalid artifact name"]
    budget = artifact.get("maxBytes")
    if budget is not None and (type(budget) is not int or size > budget):
        return [f"{label} invalid or exceeded budget"]
    if folder is not None:
        path = folder / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size != size:
            return [f"{label} file missing, linked or size mismatch"]
        sha = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                sha.update(block)
        if sha.hexdigest() != digest:
            return [f"{label} artifact SHA-256 mismatch"]
    return []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--artifacts-dir", type=Path, help="Recompute hashes of the actual candidate files")
    parser.add_argument("--commit", default=None)
    parser.add_argument("--require-release-self", action="store_true",
                        help="Verify a distribution-signed, non-debug self HAP with the local SDK")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--require-appgallery", action="store_true")
    scope.add_argument("--store-only", action="store_true")
    args = parser.parse_args()
    if args.require_release_self and (args.store_only or not args.artifacts_dir):
        parser.error("--require-release-self needs --artifacts-dir and a self candidate")
    commit = args.commit or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    path = EVIDENCE / f"{args.version}-{commit}.json"
    if not path.is_file():
        print(f"FAIL release evidence missing for {args.version} @ {commit[:12]} ({path.relative_to(ROOT)})",
              file=sys.stderr)
        return 1
    evidence = json.loads(path.read_text())
    failures = []
    if not evidence.get("ok"):
        failures.append("release evidence is not green")
    if evidence.get("commit") != commit:
        failures.append(f"evidence commit {evidence.get('commit')} != {commit}")
    if args.store_only and evidence.get("scope") != "store-only":
        failures.append("release evidence must record the Store-only scope")
    if evidence.get("version") != args.version:
        failures.append(f"evidence version {evidence.get('version')} != {args.version}")
    checks = evidence.get("checks", [])
    if not checks:
        failures.append("no release checks recorded")
    for check in checks:
        if check.get("passed") is not True or check.get("exit") != 0:
            failures.append("failed check: " + check.get("command", "?"))
    rsi = evidence.get("rsiScoreboard")
    if not rsi:
        failures.append("missing RSI scoreboard")
    else:
        scoreboard = ROOT / rsi["path"]
        if not scoreboard.is_file():
            failures.append("RSI scoreboard missing: " + rsi["path"])
        else:
            if hashlib.sha256(scoreboard.read_bytes()).hexdigest() != rsi["sha256"]:
                failures.append("RSI scoreboard hash drifted: " + rsi["path"])
    artifacts = evidence.get("artifacts", {})
    required = {"store"} if args.store_only else {"store", "self"}
    if args.require_appgallery:
        required.add("appgallery")
    if args.store_only and artifacts.keys() - required:
        failures.append("Store-only release evidence contains other variants")
    for label in sorted(required - artifacts.keys()):
        failures.append(f"missing {label} artifact evidence")
    for label, artifact in artifacts.items():
        failures.extend(check_artifact(label, artifact, args.artifacts_dir))
    if args.artifacts_dir:
        labels = {"store", "self", "appgallery"}
        commands = {entry.get("command") for entry in checks}
        for label in artifacts:
            if label not in labels or f"{label} package release metadata" not in commands:
                failures.append(f"{label} missing package identity check")
    if args.require_release_self and not failures:
        from distribution_check import check_signed_self
        failures.extend(check_signed_self(args.artifacts_dir / artifacts["self"]["file"]))
    if failures:
        for failure in failures:
            print("FAIL", failure, file=sys.stderr)
        return 1
    sizes = ", ".join(f"{label} {artifact['bytes']:,} B" for label, artifact in artifacts.items())
    print(f"G4 release gate OK: {evidence['version']} @ {commit[:12]} ({sizes})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
