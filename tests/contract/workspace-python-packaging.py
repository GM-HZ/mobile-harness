"""Offline contract for self wheel overlays, Store cleanup and extraction identity."""
import hashlib
import json
from pathlib import Path
import re
import sys
import struct
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/build"))
from harmonyos_workspace_deps import stage_workspace_dependencies

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/adaptation"))
from variant_check import valid_wheel_elf


def stage_fixture(root, payloads):
    filename = "sample-1.0.0-cp312-cp312-musllinux_1_2_aarch64.whl"
    cache = root / ".build/runtime-package-inputs/office-wheels"
    cache.mkdir(parents=True, exist_ok=True)
    source = cache / filename
    with ZipFile(source, "w") as wheel:
        for path, payload in payloads.items():
            wheel.writestr(path, payload)
    path = root / "runtime/harmonyos/dsh/office-wheels.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "pythonAbi": "cp312", "platform": "musllinux_1_2_aarch64",
        "wheels": [{"name": "sample", "version": "1.0.0",
                    "url": "https://files.pythonhosted.org/packages/fixture/" + filename,
                    "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}],
    }
    path.write_text(json.dumps(data))
    upstream = root / "vendor/repos/dsh/scripts/primary-runtime/lock.json"
    upstream.parent.mkdir(parents=True, exist_ok=True)
    upstream.write_text(json.dumps({"pythonPackages": {"sample": "1.0.0"}}))
    return path.read_bytes()


def verify(root):
    raw, native, cpp = (root / name for name in ("raw", "native", "cpp"))
    for directory in (raw, native, cpp):
        directory.mkdir()
    bindings = cpp / "guest-python.inc"
    unrelated = native / "libguest_ext_unrelated.so"
    unrelated.write_bytes(b"unrelated")
    unknown = native / "libguest_py_manual.so"
    unknown.write_bytes(b"not a generated overlay")
    stale = native / ("libguest_py_" + "0" * 16 + ".so")
    stale.write_bytes(b"older wheel binding")
    header = b"\x7fELF\x02\x01\x01".ljust(16, b"\0") + b"\x03\0\xb7\0\x01\0\0\0"
    header = header.ljust(64, b"\0")
    elf = bytearray(header.ljust(120, b"\0"))
    struct.pack_into("<Q", elf, 32, 64)
    struct.pack_into("<HH", elf, 54, 56, 1)
    struct.pack_into("<II6Q", elf, 64, 1, 5, 0, 65536, 0, len(elf), len(elf), 65536)
    assert valid_wheel_elf(elf)
    assert not valid_wheel_elf(elf[:-1])
    struct.pack_into("<Q", elf, 80, 65537)
    assert not valid_wheel_elf(elf), "a moved segment must fail even with an intact ELF header"
    libs = {
        "sample/core.cpython-312-aarch64-linux-musl.so": header + b"$ORIGIN/../sample.libs",
        "sample.libs/libsample.so.1.2": header + b"vendored library with versioned filename",
    }
    data = {"sample/__init__.py": b"VALUE = 42\n", "sample-1.0.0.dist-info/METADATA": b"Name: sample\n"}
    lock = stage_fixture(root, {**libs, **data})

    def stage(self_build):
        stage_workspace_dependencies(root, raw, self_build=self_build, native_dir=native, bindings=bindings)
        layer = raw / "workspace-python-v1.zip"
        identity = (raw / "workspace-python-id.txt").read_text()
        assert identity == hashlib.sha256(layer.read_bytes()).hexdigest()
        site = json.loads((raw / "dsh-harmony-workspace-deps.json").read_text())["pythonPackages"]
        assert (raw / "workspace-python.pth").read_text().strip() == "../../../.." + site
        return identity, site

    self_id, self_site = stage(True)
    self_key = hashlib.sha256(lock + b"\0signed-wheel-elf-v1").hexdigest()
    assert self_site == f"/opt/tools/office-python/{self_key}/site-packages"
    assert not stale.exists()
    mapping = dict(re.findall(r'^\{ "(libguest_py_[0-9a-f]{16}\.so)", "([^"]+)" \},$',
                              bindings.read_text(), re.MULTILINE))
    assert len(mapping) == len(libs)
    with ZipFile(raw / "workspace-python-v1.zip") as archive:
        for item, payload in libs.items():
            guest = self_site + "/" + item
            name = "libguest_py_" + hashlib.sha256(guest.encode()).hexdigest()[:16] + ".so"
            assert mapping[name] == guest
            assert (native / name).read_bytes() == payload
            assert (native / name).stat().st_mode & 0o111
            assert archive.read(guest[1:]) == b""
        for item, payload in data.items():
            assert archive.read((self_site + "/" + item)[1:]) == payload
    assert stage(True) == (self_id, self_site)

    store_id, store_site = stage(False)
    store_key = hashlib.sha256(lock).hexdigest()
    assert store_site == f"/opt/tools/office-python/{store_key}/site-packages"
    assert store_id != self_id
    assert all(not (native / name).exists() for name in mapping)
    assert unrelated.read_bytes() == b"unrelated" and unknown.read_bytes() == b"not a generated overlay"
    assert not re.search(r"libguest_py_", bindings.read_text())
    with ZipFile(raw / "workspace-python-v1.zip") as archive:
        for item, payload in {**libs, **data}.items():
            assert archive.read((store_site + "/" + item)[1:]) == payload
    assert stage(True) == (self_id, self_site)

    # A changed architecture must fail before publishing a native mapping or ZIP.
    non_arm64 = header[:18] + b"\x3e\0" + header[20:]
    stage_fixture(root, {**data, "sample/unsupported.so": non_arm64})
    try:
        stage(True)
    except ValueError as error:
        assert "Expected an AArch64 ELF shared library" in str(error)
    else:
        raise AssertionError("non-ARM64 wheel payload was accepted")
    assert (raw / "workspace-python-id.txt").read_text() == self_id
    assert all((native / name).is_file() for name in mapping)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="mh-workspace-python-") as fixture:
        verify(Path(fixture))
    print("Verified signed Python wheel bindings, Store cleanup and deterministic ZIP identity")
