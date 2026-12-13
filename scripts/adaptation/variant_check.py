#!/usr/bin/env python3
"""G4: assert a built HAP matches a variant definition (variants/*.json)."""
import argparse
import hashlib
import io
import json
import re
import struct
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VARIANTS = ROOT / "variants"


def load(name):
    path = Path(name)
    if not path.is_file():
        path = VARIANTS / (name + ".json")
    return json.loads(path.read_text())


def valid_wheel_elf(data):
    """Stripping a repaired musl wheel can move PT_LOAD offsets off-page."""
    if (len(data) < 64 or data[:7] != b"\x7fELF\x02\x01\x01"
            or data[16:20] != b"\x03\0\xb7\0"):
        return False
    start, = struct.unpack_from("<Q", data, 32)
    stride, count = struct.unpack_from("<HH", data, 54)
    if stride != 56 or start + count * stride > len(data):
        return False
    loadable = False
    for index in range(count):
        kind, _, offset, address, _, size, memory, align = struct.unpack_from(
            "<II6Q", data, start + index * stride)
        if kind != 1:
            continue
        if (size > memory or offset + size > len(data) or (address - offset) % 4096
                or (align > 1 and (align & (align - 1) or (address - offset) % align))):
            return False
        loadable = True
    return loadable


def check_python(archive):
    """Compare installed wheel locations with the compiled table and HAP libraries."""
    raw = "resources/rawfile/"
    lib = "libs/arm64-v8a/"
    try:
        payload = archive.read(raw + "workspace-python-v1.zip")
        if hashlib.sha256(payload).hexdigest().encode() != archive.read(raw + "workspace-python-id.txt"):
            return "Python workspace layer identity mismatch"
        site = json.loads(archive.read(raw + "dsh-harmony-workspace-deps.json"))["pythonPackages"]
        if archive.read(raw + "workspace-python.pth").decode().strip() != "../../../.." + site:
            return "Python site directory mismatch"
        table = archive.read(lib + "libpoc.so")
        expected = set()
        with zipfile.ZipFile(io.BytesIO(payload)) as wheels:
            for item in wheels.infolist():
                if not re.search(r"\.so(?:\..+)?$", Path(item.filename).name):
                    continue
                target = "/" + item.filename
                name = "libguest_py_" + hashlib.sha256(target.encode()).hexdigest()[:16] + ".so"
                if (item.file_size or not target.startswith(site + "/") or
                        target.encode() + b"\0" not in table or name.encode() + b"\0" not in table):
                    return "Python binding mismatch: " + name
                expected.add(lib + name)
                if not valid_wheel_elf(archive.read(lib + name)):
                    return "Invalid Python native library or load segment alignment: " + name
        present = {n for n in archive.namelist() if n.startswith(lib + "libguest_py_")}
        if not expected or present != expected:
            return "Python bindings and wheel libraries differ"
    except (KeyError, ValueError, zipfile.BadZipFile):
        return "missing or unreadable Python workspace layer"


def check_ptc(archive):
    prefix = "resources/rawfile/"
    members = {"amaro.cjs", "instantiate.cjs", "dsh-harmony-ptc.cjs", "dsh-harmony-ptc-worker.mjs"}
    if any(prefix + name in archive.namelist() for name in members):
        return "duplicate loose PTC runtime asset"
    try:
        payload = archive.read(prefix + "ptc-runtime-v1.zip")
        if hashlib.sha256(payload).hexdigest().encode() != archive.read(prefix + "ptc-runtime-id.txt"):
            return "PTC layer identity mismatch"
        with zipfile.ZipFile(io.BytesIO(payload)) as layer:
            if sorted(layer.namelist()) != sorted(members) or layer.testzip():
                return "unexpected or corrupt PTC layer contents"
    except (KeyError, zipfile.BadZipFile):
        return "missing or unreadable PTC layer"


KIT = "dsh/node_modules/@deepseek-ai/libreoffice-kit/lib/"


def check_office(members, carrier, delivery):
    prefix = "dsh/node_modules/@deepseek-ai/libreoffice-kit-wasm/"
    for suffix in ("assets/dsoffice.cjs", "licenses/NOTICE", "licenses/LICENSE", "licenses/DeepSeek-Harness-MIT.txt"):
        if prefix + suffix not in members:
            return "missing Office wrapper or license: " + suffix
    source = ROOT / "packages/bundles/mobile-office"
    lock = json.loads((source / "assets.json").read_text())
    declared = json.loads(carrier["dsh/package.json"]).get("mobileOffice")
    installer = carrier.get("dsh/mh-office.cjs")
    bridge = carrier.get(KIT + "mh-arkweb.cjs")
    browser = carrier.get(KIT + "mh-worker.js")
    worker = carrier.get(KIT + "worker.js", b"")
    patched = b'await bridge.run(workerData, document' in worker
    assets = {prefix + "assets/" + name for name in lock["files"]}
    if delivery == "on-demand":
        if (not patched or bridge != (source / "arkweb.cjs").read_bytes() or
                not browser or not browser.endswith((source / "browser.js").read_bytes())):
            return "self Office ArkWeb integration mismatch"
        if assets & members or declared != lock or installer != (source / "prepare.cjs").read_bytes():
            return "self Office payload, lock or installer mismatch"
    elif delivery == "bundled":
        if not worker or patched or bridge is not None or browser is not None:
            return "unexpected Office ArkWeb integration or missing offline worker"
        if not assets <= members or installer is not None or declared is not None:
            return "incomplete offline Office engine or unexpected installer"
    else:
        return "unknown Office delivery mode"


def check_delivery(archive, delivery, office):
    """Check the actual split across every core chunk and the optional ZIP."""
    raw = "resources/rawfile/"
    scope = "dsh/node_modules/@mobile-harness/lsp/"
    sdk = "dsh/node_modules/openai/"
    for library in ("libguest_sharp.so", "libguest_vips.so"):
        path = "libs/arm64-v8a/" + library
        if path not in archive.namelist() or archive.getinfo(path).file_size <= 0:
            return "Missing packaged image binding: " + library
    server = ("dsh/node_modules/pyright/", "dsh/node_modules/typescript-language-server/",
              "toolchains/lsp/node_modules/typescript/")
    members = set()
    files = {}
    carrier = {}
    try:
        chunks = json.loads(archive.read(raw + "dsh-chunks.json"))["chunks"]
        for name in [x["file"] for x in chunks] + ["dsh-layer-optional.zip"]:
            with zipfile.ZipFile(io.BytesIO(archive.read(raw + name))) as layer:
                names = layer.namelist()
                if name == "dsh-layer-optional.zip" and any(key.startswith(sdk) for key in names):
                    return "First cloud turn SDK must be present before optional extraction"
                if any(key.startswith("dsh/node_modules/@img/sharp-") and
                       (key.endswith(".node") or "/lib/libvips-cpp.so" in key) for key in names):
                    return "DSH layer must not overwrite packaged image bindings"
                members.update(names)
                for key in ("dsh/package.json", "dsh/mh-office.cjs", KIT + "worker.js",
                            KIT + "mh-arkweb.cjs", KIT + "mh-worker.js"):
                    if key in layer.namelist():
                        carrier[key] = layer.read(key)
                for key in ("delivery.json", "cordis.patch.yml", "prepare.mjs", "ts-worker.cjs"):
                    if scope + key in layer.namelist():
                        files[key] = layer.read(scope + key)
        if json.loads(archive.read(raw + "dsh-self-build.json")).get("officeDelivery") != office:
            return "Office UI variant mismatch"
        if not {sdk + file for file in ("package.json", "index.js", "index.mjs")} <= members:
            return "Incomplete first cloud turn SDK"
        problem = check_office(members, carrier, office)
        if problem:
            return problem
        patch = files["cordis.patch.yml"].decode()
        if "dsh/node_modules/typescript/lib/typescript.js" not in members:
            return "missing carrier TypeScript"
        if delivery == "bundled":
            if set(files) != {"cordis.patch.yml"}:
                return "on-demand installer in bundled variant"
            for prefix, entry in zip(server, ("langserver.index.js", "lib/cli.mjs", "lib/tsserver.js")):
                if prefix + entry not in members or prefix + entry not in patch:
                    return "missing bundled LSP entry " + entry
        elif delivery == "on-demand":
            if any(key.startswith(server) for key in members) or not files.get("prepare.mjs"):
                return "self LSP payload or installer mismatch"
            config = json.loads(files["delivery.json"])
            if files.get("ts-worker.cjs") != (ROOT / "packages/bundles/mobile-lsp/ts-worker.cjs").read_bytes():
                return "missing or stale self tsserver worker"
            edits = {p["name"]: p["cliEdit"] for p in config["packages"] if "cliEdit" in p}
            if set(edits) != {"typescript-language-server"} or "new IpcChildServerProcess(worker)" not in edits["typescript-language-server"]["after"]:
                return "missing self tsserver adaptation"
            pins = json.loads((ROOT / "runtime/harmonyos/dsh/lsp-sources.json").read_text())
            if {p["name"]: (p["version"], p["integrity"]) for p in config["packages"]} != {
                    name: (p["version"], p["integrity"]) for name, p in pins.items()}:
                return "self LSP lock mismatch"
            if patch.count("/toolchains/" + config["directory"] + "/node_modules/") != 3:
                return "self LSP entry does not use the installed release"
        else:
            return "unknown LSP delivery mode"
    except (KeyError, ValueError, zipfile.BadZipFile):
        return "invalid or missing Office or LSP carrier assets"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant")
    parser.add_argument("--hap", type=Path)
    parser.add_argument("--require-self-build-metadata", action="store_true")
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args()
    if args.list:
        for path in sorted(VARIANTS.glob("*.json")):
            data = json.loads(path.read_text())
            print(f"{path.stem}: {data.get('description', '')}")
        return 0
    if not args.variant:
        print("--variant is required", file=sys.stderr)
        return 2
    variant = load(args.variant)
    hap = args.hap
    if not hap:
        candidates = sorted(ROOT.glob(".build/artifacts/harmonyos/*-unsigned.hap"))
        hap = candidates[-1] if candidates else None
    if not hap or not Path(hap).is_file():
        print("SKIP variant check: HAP not found (pass --hap)", file=sys.stderr)
        return 2
    hap = Path(hap)
    with zipfile.ZipFile(hap) as archive:
        names = archive.namelist()
        failures = []
        for token in variant["hap"].get("present", []):
            if not any(token in name for name in names):
                failures.append(f"missing required asset {token}")
        for token in variant["hap"].get("absent", []):
            hits = [name for name in names if token in name]
            if hits:
                failures.append(f"forbidden asset {token}: {hits[:3]}")
        if "resources/rawfile/ptc-runtime-v1.zip" in variant["hap"].get("present", []):
            problem = check_ptc(archive)
            if problem:
                failures.append(problem)
        if "lspDelivery" in variant["hap"]:
            problem = check_delivery(archive, variant["hap"]["lspDelivery"], variant["hap"].get("officeDelivery"))
            if problem:
                failures.append(problem)
        if "libguest_py_" in variant["hap"].get("minimum", {}):
            problem = check_python(archive)
            if problem:
                failures.append(problem)
        maximum = variant["hap"].get("maxBytes")
        if maximum and hap.stat().st_size > maximum:
            failures.append(f"HAP too large: {hap.stat().st_size} > {maximum}")
        for token, minimum in variant["hap"].get("minimum", {}).items():
            count = sum(1 for name in names if token in name)
            if count < minimum:
                failures.append(f"too few {token}: {count} < {minimum}")
        flag_names = [name for name in names if name.endswith("dsh-self-build.json")]
        expected = variant["hap"].get("flag")
        if expected is not None:
            if len(flag_names) != 1:
                failures.append("expected exactly one dsh-self-build.json")
            else:
                flag = json.loads(archive.read(flag_names[0]))
                for key, value in expected.items():
                    actual = flag.get(key)
                    if actual != value or type(actual) is not type(value):
                        failures.append(f"flag {key}={actual!r}, expected {value!r}")
                module = json.loads(archive.read("module.json"))["module"]
                build_values = [item.get("value") for item in module.get("metadata", [])
                                if item.get("name") == "org.mobileharness.selfBuild"]
                if build_values or args.require_self_build_metadata:
                    expected_value = "true" if expected["selfBuild"] else "false"
                    if build_values != [expected_value]:
                        failures.append(f"installed self-build metadata must have one value {expected_value}")
    if failures:
        for failure in failures:
            print("FAIL", failure, file=sys.stderr)
        return 1
    print(f"G4 variant OK: {variant['name']} <- {hap.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
