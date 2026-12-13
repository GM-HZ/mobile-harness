"""Assemble the pinned DSH npm release and verify existing native bindings."""
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

# The guest runtime binds these from the HAP. An early tool call can create
# non-writable mount points before the optional ZIP arrives. Never extract
# the same bytes over those paths. Still verify both pinned inputs below.
IMAGE_BINDINGS = (
    "@img/sharp-linuxmusl-arm64/lib/sharp-linuxmusl-arm64-0.35.5.node",
    "@img/sharp-libvips-linuxmusl-arm64/lib/libvips-cpp.so.8.18.7",
)
NATIVE_MODULES = (
    *IMAGE_BINDINGS,
    "node-addon-require-builtin-linux-arm64-musl/prebuilt/linux-arm64-musl-napi-v9.node",
    "@deepseek-ai/node-addon-system-linux-arm64/bin/musl/system.node",
    "@deepseek-ai/node-addon-system-linux-arm64/bin/landlock-run",
    "@vscode/ripgrep-linux-arm64/bin/rg",
    "@koromix/koffi-linux-arm64/musl_arm64/koffi.node",
)
ARCHIVE = "dsh-layer.zip"
OPTIONAL_ARCHIVE = "dsh-layer-optional.zip"
CHUNKS = 8
MANIFEST = "dsh-chunks.json"
# Runtime does not need type declarations, source maps, test suites or prose.
# Dropping them cuts 1.08GB / 99,770 files by roughly a third and shortens the
# first-boot extraction, which dominates cold start. Set HARMONY_DSH_PRUNE=0 to
# keep the raw npm tree for debugging.
PRUNE_PATTERNS = (
    re.compile(r"\.map$"),
    re.compile(r"\.d\.ts$"),
    re.compile(r"/(?:test|tests|__tests__|spec)/"),
    re.compile(r"node_modules/node-pty/prebuilds/"),
    # npm may include glibc and Windows optional payloads even on musl. Keep
    # the package metadata, JS interfaces, notices and all guest musl bindings.
    re.compile(r"node_modules/@img/sharp-(?:libvips-)?linux-arm64/lib/.*\.(?:node|so(?:\.\d+)*)$"),
    re.compile(r"node_modules/node-addon-require-builtin-linux-arm64-gnu/prebuilt/.*\.node$"),
    re.compile(r"node_modules/@deepseek-ai/node-addon-system-linux-arm64/bin/glibc/.*\.node$"),
    re.compile(r"node_modules/@koromix/koffi-linux-arm64/linux_arm64/.*\.node$"),
    re.compile(r"node_modules/@deepseek-ai/dsh-cua-windows/native/bin/.*\.(?:exe|dll|pdb)$"),
    re.compile(r"node_modules/node-pty/third_party/conpty/.*\.(?:exe|dll|lib|pdb)$"),
    re.compile(r"node_modules/@deepseek-ai/libreoffice-kit/frame-forwarding/prebuilds/.*\.(?:node|lib|dll)$"),
    # The Kit publishes a glibc-only Linux package without a libc constraint.
    # It cannot be loaded by the OHOS host or the musl workspace.
    re.compile(r"node_modules/@deepseek-ai/libreoffice-kit-linux-[^/]+-glibc/"),
)
# Heavy payloads that are only imported when their feature is used. They stay
# in the HAP but are extracted as a second archive in parallel with the core
# layer, keeping first-boot wall time close to the core layer.
OPTIONAL_PATTERNS = (
    re.compile(r"libreoffice-kit-wasm/"),
    re.compile(r"node_modules/sherpa-onnx[^/]*/"),
    re.compile(r"dsh-experimental-client-ui-forge/"),
    re.compile(r"dsh-experimental-liveshare/"),
    re.compile(r"dsh-client-ui-sidebar-documentpreview/"),
    re.compile(r"node_modules/@img/sharp"),
    re.compile(r"node_modules/@google/genai/"),
    re.compile(r"node_modules/@anthropic-ai/"),
    re.compile(r"dsh-experimental-inspector/"),
    re.compile(r"node_modules/pyright/"),
    re.compile(r"toolchains/lsp/node_modules/typescript/"),
    # pi-ai uses openai for the first cloud turn, before optional extraction.
    re.compile(r"node_modules/@opentelemetry/"),
    re.compile(r"node_modules/@smithy/"),
    re.compile(r"node_modules/@aws-sdk/"),
)


def pruned(name: str) -> bool:
    if os.environ.get("HARMONY_DSH_PRUNE") == "0":
        return False
    return any(pattern.search(name) for pattern in PRUNE_PATTERNS)


def scoped_zod_owners(pinned):
    """Hoist only identical, locked DSH copies. Keep the root SDK version separate."""
    owners = []
    integrity = set()
    root = pinned.get("node_modules/zod", {})
    for path, package in pinned.items():
        match = re.fullmatch(r"node_modules/@deepseek-ai/(dsh-[a-z0-9-]+)", path)
        if not match:
            continue
        requested = package.get("dependencies", {}).get("zod")
        nested = pinned.get(path + "/node_modules/zod")
        if not requested and not nested:
            continue
        resolved = nested if nested is not None else root
        if (resolved.get("version") != "4.6.6" or requested != resolved["version"]
                or not resolved.get("integrity") or resolved.get("dependencies")):
            raise ValueError(f"Review scoped Zod resolution for {path}")
        integrity.add(resolved["integrity"])
        if nested is None:
            continue
        if "os" not in package or "linux" in package["os"]:
            owners.append(match[1])
    if len(integrity) != 1:
        raise ValueError("Expected a single locked DSH Zod payload")
    return sorted(owners)


def layer_path(name, owners):
    # Both Node loaders search the scope before the carrier's node_modules.
    match = re.fullmatch(r"dsh/node_modules/@deepseek-ai/([^/]+)/node_modules/zod/(.+)", name)
    if not match:
        return name
    if match[1] not in owners:
        raise ValueError(f"Unreviewed scoped Zod owner: {match[1]}")
    if match[1] != owners[0]:
        return None
    return "dsh/node_modules/@deepseek-ai/node_modules/zod/" + match[2]


def chunk_index(name: str) -> int:
    """Group every file of a package into one chunk so upgrades replace whole packages."""
    parts = name.split("/")
    if len(parts) >= 4 and parts[0] == "dsh" and parts[1] == "node_modules":
        key = "/".join(parts[:4]) if parts[2].startswith("@") else "/".join(parts[:3])
    elif len(parts) >= 2:
        key = "/".join(parts[:2])
    else:
        key = name
    return int(hashlib.sha256(key.encode()).hexdigest()[:8], 16) % CHUNKS
# Advertise the official optional bundles validated on HarmonyOS. Selection
# remains in the user's profile; an installation dependency only makes a
# bundle available to PluginManager without downloading another copy.
OPTIONAL_BUNDLES = (
    "@deepseek-ai/dsh-experimental-auto-review",
    "@deepseek-ai/dsh-experimental-badge-skill-bundle",
    "@deepseek-ai/dsh-experimental-cot-translation-bundle",
    "@deepseek-ai/dsh-experimental-forge-bundle",
    "@deepseek-ai/dsh-experimental-inspector-profile",
    "@deepseek-ai/dsh-experimental-liveshare",
    "@deepseek-ai/dsh-experimental-plugin-market-bundle",
    "@deepseek-ai/dsh-experimental-ralph-bundle",
    "@deepseek-ai/dsh-experimental-session-search",
    "@deepseek-ai/dsh-experimental-session-titles-bundle",
    "@deepseek-ai/dsh-experimental-tool-worktree",
    "@deepseek-ai/dsh-experimental-voice-input-bundle",
)


# Only prelink static imports between pinned ESM files that ship together in the core.
BOOT_MODULE = re.compile(
    r"dsh/node_modules/(?:@deepseek-ai/[^/]+/lib/[^/]+|@earendil-works/pi-ai/dist/.+|"
    r"(?:@deepseek-ai/node_modules/)?zod/.+)\.js$")


def startup_indexes(node, modules, indexer, inputs):
    """Use Node and the pinned DSH resolver over the final carrier layout."""
    with TemporaryDirectory(prefix="mh-graph-") as tmp:
        tree = Path(tmp).resolve()
        for name, data in inputs.items():
            target = tree / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        subprocess.run([str(node), "--expose-internals", "--experimental-vm-modules", "--experimental-import-meta-resolve",
                        str(indexer), str(modules / "@deepseek-ai/dsh-app-boot/lib/index.js")],
                       cwd=tree, check=True)
        return {name: (tree / name).read_bytes() for name in ("mh-installation.json", "mh-esm.json", "mh-plugin-meta.json")}


def ts_worker_edit(patch, target):
    """Compile the rehearsed one-hunk patch into a signed install-time edit."""
    lines = patch.read_text().splitlines(keepends=True)
    if not lines[2].startswith("@@ ") or any(line[0] not in " +-" for line in lines[3:]):
        raise ValueError("Review self TS worker patch")
    before, after = ("".join(line[1:] for line in lines[3:] if line[0] in group) for group in (" -", " +"))
    if target.read_text().count(after) != 1:
        raise ValueError("Unexpected patched language server")
    return dict(before=before, after=after)


def lsp_payload(modules, pinned, patch):
    """Publish only the exact registry inputs used by this carrier, with offline entry checks."""
    packages = []
    for name in ("typescript-language-server", "typescript", "pyright"):
        record = pinned["node_modules/" + name]
        version = record["version"]
        if (record.get("resolved") != f"https://registry.npmjs.org/{name}/-/{name}-{version}.tgz" or
                not record["integrity"].startswith("sha512-") or record.get("dependencies")):
            raise ValueError(f"Review self LSP package: {name}")
        directory = modules / name
        runtime = {path.relative_to(directory).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                   for path in sorted(directory.rglob("*"))
                   if path.is_file() and (path.suffix in (".js", ".mjs") or path.name == "package.json")}
        packages.append(dict(name=name, version=version, integrity=record["integrity"], runtime=runtime))
        if name == "typescript-language-server":
            packages[-1]["cliEdit"] = ts_worker_edit(patch, directory / "lib/cli.mjs")
    # Keep the install format and archive pins in the versioned directory identity.
    key = hashlib.sha256(json.dumps([1, packages], sort_keys=True).encode()).hexdigest()[:20]
    return dict(directory="lsp-" + key, packages=packages)


def workspace_compiler_manifest(compiler, directory):
    """Check the installed compiler without scanning for old LSP versions."""
    install = directory + "/node_modules/typescript/"
    paths = [compiler / "bin/tsc", compiler / "package.json"]
    paths.extend(path for path in sorted((compiler / "lib").rglob("*"))
                 if path.is_file() and path.suffix in (".js", ".json", ".ts"))
    if not (compiler / "lib/lib.es2022.full.d.ts").is_file():
        raise ValueError("The pinned TypeScript package has no standard library")
    rows = [install + "bin/tsc"]
    for path in paths:
        checksum = hashlib.sha256(path.read_bytes()).hexdigest()
        rows.append(checksum + "  " + install + path.relative_to(compiler).as_posix())
    return ("\n".join(rows) + "\n").encode()


def mobile_bundle(bundle, modules, pinned, on_demand):
    files = {name: (bundle / name).read_bytes() for name in ("package.json", "cordis.patch.yml")}
    if on_demand:
        lock = lsp_payload(modules, pinned, bundle.parents[2] / "patches/self-ts-worker.patch")
        files["ts-worker.cjs"] = (bundle / "ts-worker.cjs").read_bytes()
        metadata = json.loads(files["package.json"])
        metadata["description"] = "启用时从 npm 下载并校验约 9 MiB 的 TypeScript 和 Python 语言服务。插件使用应用权限。"
        patch = files["cordis.patch.yml"].decode()
        for pkg in lock["packages"]:
            name = pkg["name"]
            del metadata["dependencies"][name]
            before = ("toolchains/lsp" if name == "typescript" else "dsh") + "/node_modules/" + name + "/"
            if patch.count(before) != 1:
                raise ValueError(f"Review LSP entry: {name}")
            patch = patch.replace(before, "toolchains/" + lock["directory"] + "/node_modules/" + name + "/")
        files["package.json"] = json.dumps(metadata, ensure_ascii=False).encode()
        files["cordis.patch.yml"] = patch.encode()
        files["prepare.mjs"] = (bundle / "prepare.mjs").read_bytes()
        files["delivery.json"] = json.dumps(lock).encode()
        files["workspace-tsc.sha256"] = workspace_compiler_manifest(modules / "typescript", lock["directory"])
    return files


OFFICE = "node_modules/@deepseek-ai/libreoffice-kit-wasm/"


def office_worker(modules, office):
    # Export just the pure Kit session, conversion and raster functions. These
    # spans are pinned to one exact release; never evaluate document-supplied JS.
    source = (modules / "@deepseek-ai/libreoffice-kit/lib/worker.js").read_bytes()
    if hashlib.sha256(source).hexdigest() != "8b1f790435dd6e3d3c5c1c0b59d74550948c9204d62abc1bf63f61fbe7145aa1":
        raise ValueError("Review Office browser functions for the new Kit")
    lines = source.splitlines(keepends=True)
    spans = [
        (11, 44),     # error categories
        (84, 121),    # font-family priority
        (511, 535),   # font preloading and MEMFS configuration
        (609, 611),   # profile XML
        (619, 629),   # output validation
        (634, 1419),  # WASM session, conversion, raster and PNG
    ]
    functions = b"\n".join(b"".join(lines[start - 1:end]) for start, end in spans)
    return b"\n;\n".join([(modules / "fflate/umd/index.js").read_bytes(), functions,
                           (office / "browser.js").read_bytes()])


def office_assets(modules, pinned, lock):
    package = pinned[OFFICE.rstrip("/")]
    url = "https://registry.npmjs.org/@deepseek-ai/libreoffice-kit-wasm/-/libreoffice-kit-wasm-" + lock["version"] + ".tgz"
    if (package["version"], package["resolved"], package["integrity"]) != (lock["version"], url, lock["integrity"]):
        raise ValueError("Office engine does not match the carrier lock")
    if set(lock["files"]) != {"dsoffice.data", "dsoffice.wasm"}:
        raise ValueError("Unexpected Office payload")
    omit = set()
    for name, metadata in lock["files"].items():
        leaf = OFFICE + "assets/" + name
        path = modules.parent / leaf
        if path.stat().st_size != metadata["size"] or hashlib.sha256(path.read_bytes()).hexdigest() != metadata["sha256"]:
            raise ValueError("Office engine file mismatch: " + name)
        omit.add("dsh/" + leaf)
    return omit


def stage_dsh(root, raw, inputs, *, on_demand=False, office_on_demand=False):
    entry_root = inputs / "entry"
    baseline = entry_root / "src/main/resources/rawfile/dsh-layer.zip"
    binding = entry_root / "libs/arm64-v8a/libguest_require_builtin.so"
    manifest = root / "runtime/harmonyos/dsh"
    lock = manifest / "package-lock.json"
    # This layer also carries our application manifest. Cache the complete
    # recipe, not only npm's dependency graph.
    bundle = root / "packages/bundles/mobile-lsp"
    bundle_files = [bundle / "package.json", bundle / "cordis.patch.yml"]
    application = json.loads((manifest / "package.json").read_text())
    for package, version in json.loads(bundle_files[0].read_text())["dependencies"].items():
        if application["dependencies"].get(package) != version:
            raise ValueError(f"Mobile LSP bundle dependency mismatch: {package}")
    # Our bundle is built from this repository, not fetched from npm. Declare
    # it in the final carrier so PluginManager recognizes shipped ownership.
    bundle_manifest = json.loads(bundle_files[0].read_text())
    application["dependencies"][bundle_manifest["name"]] = bundle_manifest["version"]
    if on_demand:
        bundle_files.extend([bundle / "prepare.mjs", bundle / "ts-worker.cjs"])
        for name in ("pyright", "typescript-language-server"):
            del application["dependencies"][name]
    patch_dir = root / "patches"
    patch_bytes = b''.join(path.name.encode() + path.read_bytes()
                           for path in sorted(patch_dir.glob("*.patch")) if path.is_file())
    indexer = root / "runtime/harmonyos/packaging/index-host.mjs"
    office = bundle.parent / "mobile-office"
    if office_on_demand:
        bundle_files.extend(office / name for name in ("assets.json", "prepare.cjs", "arkweb.cjs", "browser.js"))
        application["mobileOffice"] = json.loads((office / "assets.json").read_text())
    key = hashlib.sha256(binding.read_bytes() + bytes([on_demand, office_on_demand, os.environ.get("HARMONY_DSH_PRUNE") != "0"]) + (patch_dir / "series.json").read_bytes() + indexer.read_bytes() + lock.read_bytes() + (manifest / "package.json").read_bytes() + Path(__file__).read_bytes() + b''.join(file.read_bytes() for file in bundle_files) + patch_bytes).hexdigest()
    pinned = json.loads(lock.read_text())["packages"]
    owners = scoped_zod_owners(pinned)
    for package, source in json.loads((manifest / "lsp-sources.json").read_text()).items():
        recorded = pinned["node_modules/" + package]
        checkout = root / source["source"]
        package_json = checkout / source.get("packageJson", "package.json")
        head = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip()
        if (head != source["commit"] or recorded["version"] != source["version"] or
                recorded["integrity"] != source["integrity"] or
                json.loads(package_json.read_text())["version"] != source["version"]):
            raise ValueError(f"LSP source / npm pin mismatch: {package}")
    cache = root / ".build/dsh-runtime" / key
    archive = cache / ARCHIVE
    if not (cache / MANIFEST).is_file():
        cache.mkdir(parents=True, exist_ok=True)
        for source in (manifest / "package.json", lock):
            shutil.copy2(source, cache / source.name)
        modules = cache / "node_modules"
        node = Path(os.environ["HARMONY_BUILD_NODE"])
        subprocess.run([
            str(node), str(node.with_name("npm")), "ci", "--ignore-scripts", "--omit=dev",
            "--cpu=arm64", "--os=linux", "--libc=musl", "--bin-links=false",
            "--registry=https://registry.npmjs.org", "--no-audit", "--no-fund",
        ], cwd=cache, check=True)

        expected = json.loads(lock.read_text())["packages"]["node_modules/@deepseek-ai/dsh"]["version"]
        current = json.loads((modules / "@deepseek-ai/dsh/package.json").read_text())["version"]
        if current != expected:
            raise ValueError(f"Installed DSH {current}, expected {expected}")
        official = pinned["node_modules/@deepseek-ai/dsh"]["dependencies"]
        for name in OPTIONAL_BUNDLES:
            version = pinned["node_modules/" + name]["version"]
            folder = modules / name
            metadata = json.loads((folder / "package.json").read_text())
            patch = metadata.get("dsh", {}).get("bundle", {}).get("patch")
            if (official.get(name) != version or version != expected or metadata.get("version") != version
                    or not isinstance(patch, str) or not (folder / patch).is_file()):
                raise ValueError(f"Invalid official optional bundle: {name}")
            application["dependencies"][name] = version
        with ZipFile(baseline) as prior:
            for name in NATIVE_MODULES:
                payload = (modules / name).read_bytes()
                if name.startswith("node-addon-require-builtin-linux-arm64-musl/"):
                    # The new signed input is pinned separately from the legacy layer.
                    expected_binding = binding.read_bytes()
                else:
                    expected_binding = prior.read("dsh/node_modules/" + name)
                if payload != expected_binding:
                    raise ValueError(f"DSH native input changed and needs a new HAP binding: {name}")
        # patches/series.json replaces fragile boot-time string surgery where a
        # package-level fix is enough (see patches/README.md).
        browser_worker = office_worker(modules, office) if office_on_demand else None
        if browser_worker:
            # Parse as a classic Web Worker, without Node's CommonJS wrapper.
            parse = "new (require('node:vm').Script)(require('node:fs').readFileSync(0, 'utf8'))"
            subprocess.run([str(node), "-e", parse], input=browser_worker, check=True)
        series_path = patch_dir / "series.json"
        if series_path.is_file():
            for entry in json.loads(series_path.read_text())["patches"]:
                if entry.get("onDemandOffice") and not office_on_demand:
                    continue
                if entry.get("onDemandLsp") and not on_demand:
                    continue
                subprocess.run(["patch", "-p1", "--forward", "--batch", "-s",
                                "-i", str(patch_dir / entry["file"])], cwd=modules, check=True)
                target = modules / entry["package"] / entry["path"]
                if entry["marker"] not in target.read_text():
                    raise ValueError(f"patch marker missing after apply: {entry['file']}")

        canonical = modules / "@deepseek-ai" / owners[0] / "node_modules" if owners else modules
        if not (canonical / "zod/package.json").is_file():
            raise ValueError("Missing canonical DSH Zod input")
        chunk_paths = [cache / f"dsh-layer-{index}.zip" for index in range(CHUNKS)]
        chunk_pending = [path.with_suffix(".tmp") for path in chunk_paths]
        optional_pending = cache / (OPTIONAL_ARCHIVE + ".tmp")
        try:
            outputs = [ZipFile(path, "w") for path in chunk_pending]
            optional_output = ZipFile(optional_pending, "w")
            try:
                inputs = {}
                omitted = office_assets(modules, pinned, application["mobileOffice"]) if office_on_demand else set()

                def write(name: str, payload: bytes) -> None:
                    if name in omitted:
                        return
                    # Keep the small engine wrapper and its licenses available before background extraction.
                    core_office = office_on_demand and name.startswith("dsh/" + OFFICE)
                    optional_file = not core_office and any(pattern.search(name) for pattern in OPTIONAL_PATTERNS)
                    # Include all display resources of core DSH packages in the indexer's
                    # final layout. Optional files must stay on the live resolution path.
                    display = not optional_file and re.fullmatch(
                        r"dsh/node_modules/@deepseek-ai/dsh-[^/]+/(locale/.+\.json|icon\.svg)", name)
                    if (display or (name.startswith("dsh/") and name.endswith("/package.json")) or
                            (not optional_file and BOOT_MODULE.fullmatch(name) and not name.endswith("/client.js"))):
                        inputs[name[4:]] = payload
                    if optional_file:
                        target = optional_output
                    else:
                        target = outputs[chunk_index(name)]
                    target.writestr(ZipInfo(name), payload, compress_type=ZIP_DEFLATED, compresslevel=9)

                write("dsh/package.json", (json.dumps(application, indent=2) + '\n').encode())
                if office_on_demand:
                    write("dsh/mh-office.cjs", (office / "prepare.cjs").read_bytes())
                    kit = "dsh/node_modules/@deepseek-ai/libreoffice-kit/lib/"
                    write(kit + "mh-arkweb.cjs", (office / "arkweb.cjs").read_bytes())
                    write(kit + "mh-worker.js", browser_worker)
                for file, content in mobile_bundle(bundle, modules, pinned, on_demand).items():
                    write("dsh/node_modules/@mobile-harness/lsp/" + file, content)
                for path in sorted(modules.rglob("*")):
                    if path.is_symlink():
                        raise ValueError(f"Unexpected npm symlink: {path}")
                    if path.is_file():
                        if path.relative_to(modules).as_posix() in IMAGE_BINDINGS:
                            continue
                        name = "dsh/" + path.relative_to(cache).as_posix()
                        if on_demand and name.startswith(("dsh/node_modules/pyright/",
                                                          "dsh/node_modules/typescript-language-server/")):
                            continue
                        if pruned(name):
                            continue
                        target = layer_path(name, owners)
                        if target is not None:
                            write(target, path.read_bytes())
                compiler = modules / "typescript"
                for path in ([] if on_demand else sorted(compiler.rglob("*"))):
                    if path.is_file():
                        name = "toolchains/lsp/node_modules/typescript/" + path.relative_to(compiler).as_posix()
                        if pruned(name):
                            continue
                        write(name, path.read_bytes())
                for file, content in startup_indexes(node, modules, indexer, inputs).items():
                    write("dsh/" + file, content)
            finally:
                for output in outputs:
                    output.close()
                optional_output.close()
            manifest = {"schema": 1, "chunks": []}
            for index, (path, pending) in enumerate(zip(chunk_paths, chunk_pending)):
                pending.replace(path)
                manifest["chunks"].append({
                    "file": path.name,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                })
            (cache / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n")
            optional = cache / OPTIONAL_ARCHIVE
            optional_pending.replace(optional)
        finally:
            for pending in chunk_pending:
                pending.unlink(missing_ok=True)
            optional_pending.unlink(missing_ok=True)

    for path in sorted(cache.glob("dsh-layer-*.zip")):
        if path.name == OPTIONAL_ARCHIVE:
            continue
        shutil.copy2(path, raw / path.name)
    shutil.copy2(cache / MANIFEST, raw / MANIFEST)
    (raw / "dsh-zod-owners.json").write_text(json.dumps(owners))
    optional = cache / OPTIONAL_ARCHIVE
    if optional.is_file():
        shutil.copy2(optional, raw / OPTIONAL_ARCHIVE)
        (raw / "dsh-optional-runtime-id.txt").write_text(hashlib.sha256(optional.read_bytes()).hexdigest())
    else:
        (raw / "dsh-optional-runtime-id.txt").write_text("")
    (raw / "dsh-lsp.patch.yml").unlink(missing_ok=True)
    # A same-DSH-version production dependency change must invalidate unpack.
    # User profiles/workspaces live outside this immutable release directory.
    (raw / "dsh-runtime-id.txt").write_text(
        hashlib.sha256((cache / MANIFEST).read_bytes()).hexdigest())
