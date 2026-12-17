#!/usr/bin/env python3
"""Export only the G4-checked unsigned self HAP and pinned build inputs."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/build"))
from community_hap import digest, require, verify_input


def add_file(archive, name, source, expected):
    require(not source.is_symlink() and source.is_file(), f"missing or linked input: {name}")
    sha = hashlib.sha256()
    with source.open("rb") as src, archive.open(name, "w") as dst:
        for block in iter(lambda: src.read(1024 * 1024), b""):
            sha.update(block)
            dst.write(block)
    require(sha.hexdigest() == expected, f"checksum mismatch: {name}")


def add_inputs(archive, inputs, manifest):
    root = inputs.resolve()
    names = set()
    for line in manifest.splitlines():
        checksum, name = line.split(maxsplit=1)
        rel = PurePosixPath(name)
        require(name not in names and rel.parts[0] == "entry" and ".." not in rel.parts and
                str(rel) == name and "\\" not in name and rel.suffix in {".so", ".zip", ".gz", ".node", ""} and
                (root / rel).resolve().is_relative_to(root), f"invalid pinned path: {name}")
        names.add(name)
        add_file(archive, name, root / rel, checksum)
    require(names, "empty build input list")


def export(folder, inputs, output):
    version = json.loads((ROOT / "apps/harmonyos/AppScope/app.json5").read_text())["app"]["versionName"]
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    subprocess.run([sys.executable, "scripts/adaptation/release_gate.py", "--version", version,
                    "--commit", commit, "--require-appgallery", "--artifacts-dir", str(folder.resolve())],
                   cwd=ROOT, check=True)
    record = ROOT / f"docs/evidence/release/{version}-{commit}.json"
    item = json.loads(record.read_text())["artifacts"]["self"]
    hap = folder / item["file"]
    app = verify_input(hap, item["sha256"])
    require(app["versionName"] == version, "wrong community version")
    name = f"dsh-mh-harmonyos-self-arm64-v{version}"
    filename = name + "-unsigned.hap"
    require(not output.exists(), "choose a fresh output directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        dest = Path(tmp) / "community"
        dest.mkdir()
        kit = dest / (name + ".zip")
        with ZipFile(kit, "w", compression=ZIP_STORED) as archive:
            add_file(archive, filename, hap, item["sha256"])
            archive.writestr(filename + ".sha256", f"{item['sha256']}  {filename}\n")
            archive.write(ROOT / "scripts/build/community_hap.py", "community_hap.py")
            archive.write(ROOT / "docs/community-install.md", "README.md")
            archive.writestr("SOURCE.txt", f"{commit}\n{version} build {app['versionCode']} self\n")
        if inputs:
            with ZipFile(dest / f"dsh-mh-build-inputs-v{version}.zip", "w", compression=ZIP_DEFLATED,
                         compresslevel=1) as archive:
                add_inputs(archive, inputs, (ROOT / "docs/build-inputs.sha256").read_text())
        with (dest / "SHA256SUMS").open("w", encoding="utf-8") as sums:
            for path in sorted(dest.glob("*.zip")):
                with path.open("rb") as stream:
                    print(digest(stream), path.name, sep="  ", file=sums)
        dest.rename(output)
    print(f"Local community artifacts only: {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts-dir", type=Path, required=True)
    parser.add_argument("--inputs-dir", type=Path, help="also export only files pinned in docs/build-inputs.sha256")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    export(args.artifacts_dir, args.inputs_dir, args.output)
