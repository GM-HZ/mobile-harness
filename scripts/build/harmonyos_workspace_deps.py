"""Stage the upstream Office Python package set for the Alpine guest."""

import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from harmonyos_guest_extras import PIP_WHEEL, locked_archive

NATIVE_NAME = re.compile(r"libguest_py_[0-9a-f]{16}\.so")
WHEEL_LIBRARY = re.compile(r"\.so(?:\..+)?$")
SIGNED_LAYOUT = b"\0signed-wheel-elf-v1"


def stage_signed_wheel_library(contents, guest_path, directory, native_files):
    if not re.fullmatch(r"[A-Za-z0-9._+/-]+", guest_path):
        raise ValueError(f"Unsafe native wheel binding: {guest_path}")
    header = contents.read(64)
    if (len(header) != 64 or header[:7] != b"\x7fELF\x02\x01\x01" or
            header[16:24] != b"\x03\x00\xb7\x00\x01\x00\x00\x00"):
        raise ValueError(f"Expected an AArch64 ELF shared library: {guest_path}")
    key = hashlib.sha256(guest_path.encode()).hexdigest()[:16]
    name = f"libguest_py_{key}.so"
    payload = directory / name
    with payload.open("xb") as output:
        output.write(header)
        shutil.copyfileobj(contents, output)
    payload.chmod(0o755)
    native_files[name] = guest_path


def stage_workspace_dependencies(root, raw, *, self_build: bool = False, native_dir=None, bindings=None):
    if (native_dir is None) != (bindings is None) or (self_build and native_dir is None):
        raise ValueError("Supply the native library directory and binding header together for self packaging")
    lock_path = root / "runtime/harmonyos/dsh/office-wheels.json"
    lock_bytes = lock_path.read_bytes()
    lock = json.loads(lock_bytes)
    upstream = root / "vendor/repos/dsh/scripts/primary-runtime/lock.json"
    packages = {wheel["name"]: wheel["version"] for wheel in lock["wheels"]}
    if packages != json.loads(upstream.read_text())["pythonPackages"]:
        raise ValueError("Harmony Office wheels do not match the pinned DSH distribution versions")
    abi, platform = lock["pythonAbi"], lock["platform"]
    if (abi, platform) != ("cp312", "musllinux_1_2_aarch64"):
        raise ValueError("Expected the Harmony guest's CPython 3.12 ARM64 musl wheels")

    # Keep Store's existing site and isolate self placeholders from full wheel files.
    identity = hashlib.sha256(lock_bytes + (SIGNED_LAYOUT if self_build else b"")).hexdigest()
    site = "opt/tools/office-python/" + identity + "/site-packages/"
    cache = root / ".build/runtime-package-inputs/office-wheels"
    seen = set()
    native_files = {}
    layer = raw / "workspace-python-v1.zip"
    with TemporaryDirectory(prefix="workspace-python-", dir=raw) as scratch:
        pending = Path(scratch)
        pending_layer = pending / layer.name
        with ZipFile(pending_layer, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr(ZipInfo("opt/tools/node_modules/"), b"")
            for wheel in lock["wheels"]:
                url = urlsplit(wheel["url"])
                directory, filename = wheel["url"].rsplit("/", 1)
                if (url.scheme != "https" or url.netloc != "files.pythonhosted.org"
                        or url.query or url.fragment or not filename.endswith((
                            f"-{abi}-{abi}-{platform}.whl", "-none-any.whl",
                        ))):
                    raise ValueError(f"Unexpected wheel source or platform: {wheel['name']}")
                source = locked_archive(directory + "/", {"archive": filename, "sha256": wheel["sha256"]}, cache)
                with ZipFile(source) as package:
                    for member in package.infolist():
                        if member.is_dir():
                            continue
                        entry = PurePosixPath(member.filename)
                        if (not entry.parts or entry.is_absolute() or ".." in entry.parts or "\\" in member.filename
                                or entry.as_posix() != member.filename or stat.S_ISLNK(member.external_attr >> 16)
                                or member.filename in seen):
                            raise ValueError(f"Unsafe wheel path: {member.filename}")
                        if entry.parts[0].endswith(".data") and entry.parts[1:2] != ("scripts",):
                            raise ValueError(f"Unsupported wheel install scheme: {member.filename}")
                        seen.add(member.filename)
                        output = ZipInfo(site + entry.as_posix())
                        output.compress_type = ZIP_DEFLATED
                        with package.open(member) as contents:
                            if self_build and WHEEL_LIBRARY.search(entry.name):
                                stage_signed_wheel_library(contents, "/" + output.filename, pending, native_files)
                                archive.writestr(output, b"")
                            else:
                                with archive.open(output, "w") as destination:
                                    shutil.copyfileobj(contents, destination)

        if self_build and not native_files:
            raise ValueError("Self workspace Python wheels have no native libraries to bind")
        if native_dir is not None:
            for name in native_files:
                (pending / name).replace(native_dir / name)
            for stale in native_dir.glob("libguest_py_*.so"):
                if NATIVE_NAME.fullmatch(stale.name) and stale.name not in native_files:
                    stale.unlink()
            bindings.write_text(
                "/* Generated by scripts/build/harmonyos_workspace_deps.py. */\n"
                + "".join(f'{{ "{name}", "{guest}" }},\n' for name, guest in sorted(native_files.items()))
            )
        pending_layer.replace(layer)

    digest = hashlib.sha256()
    with layer.open("rb") as contents:
        for block in iter(lambda: contents.read(1024 * 1024), b""):
            digest.update(block)
    # site.py resolves a .pth entry relative to the distro site-packages directory.
    (raw / "workspace-python.pth").write_text("../../../../" + site.rstrip("/") + "\n")
    descriptor = {
        "python": "/usr/bin/python3",
        "node": "/bin/node",
        "pnpm": "/pnpm-harmony-v2/bin/pnpm.mjs",
        "pythonPackages": "/" + site.rstrip("/"),
        "nodePackages": "/opt/tools/node_modules",
        "pythonDistributions": {**packages, "pip": PIP_WHEEL.split("-")[1]},
    }
    (raw / "dsh-harmony-workspace-deps.json").write_text(json.dumps(descriptor) + "\n")
    (raw / "workspace-python-id.txt").write_text(digest.hexdigest())
