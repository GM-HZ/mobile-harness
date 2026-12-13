"""Exercise the managed Bash entrypoints using isolated paths and a recording Node stub."""
import json
import os
from pathlib import Path
import runpy
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "runtime/harmonyos/tools/workspace-tools.bash"
DEFAULTS = {
    "node_linker": "hoisted",
    "package_import_method": "copy",
    "prefer_symlinked_executables": "false",
    "ignore_scripts": "true",
}


def run(root):
    node = root / "node"
    pnpm = root / "pnpm.mjs"
    carrier = root / "carrier"
    commands = root / "commands"
    commands.mkdir()
    pnpm.touch()
    sha256sum = shutil.which("sha256sum")
    checker = [sha256sum, "-c", "-"] if sha256sum else [shutil.which("shasum"), "-a", "256", "-c", "-"]
    busybox = root / "busybox"
    busybox.write_text("#!/bin/bash\n[[ $1 == sha256sum && $2 == -c && $3 == - ]] || exit 2\n"
                       f"exec {shlex.join(checker)}\n")
    node.write_text(f"#!{sys.executable}\n"
                    "import json, os, sys\n"
                    "print(json.dumps([sys.argv[1:], "
                    "{k.removeprefix('pnpm_config_'): v for k, v in os.environ.items() "
                    "if k.startswith('pnpm_config_')}]))\n"
                    "sys.exit(int(os.environ.get('NODE_EXIT', '0')))\n")
    node.chmod(0o700)
    busybox.chmod(0o700)
    bootstrap = root / "workspace-tools.bash"
    script = SOURCE.read_text()
    for guest, host in {
        "/bin/node": node,
        "/bin/busybox": busybox,
        "/pnpm-harmony-v2/bin/pnpm.mjs": pnpm,
        "/.dsh-0.3.0-rc.1": carrier,
    }.items():
        script = script.replace(guest, str(host))
    bootstrap.write_text(script)

    def shell(command, **overrides):
        return subprocess.run(["/bin/bash", "-uc", command], cwd=root, capture_output=True, text=True,
                              env={"PATH": str(commands), "BASH_ENV": str(bootstrap),
                                   "HARMONY_PROOT_MANAGED_SHELL": "1", **overrides})

    args, settings = json.loads(shell("pnpm -C 'some project' i --ignore-scripts=false").stdout)
    assert args == [str(pnpm), "-C", "some project", "i", "--ignore-scripts=false"]
    assert settings == dict(DEFAULTS, pm_on_fail="warn", runtime_on_fail="error")
    args, settings = json.loads(shell("pnpm add fixture", PNPM_CONFIG_NODE_LINKER="isolated").stdout)
    assert args == [str(pnpm), "add", "fixture"] and settings["node_linker"] == "isolated"
    for command in ("pnpm run install -- --foo", "pnpm exec install -h", "pnpm --unknown install"):
        args, settings = json.loads(shell(command).stdout)
        assert args == [str(pnpm), *shlex.split(command)[1:]]
        assert DEFAULTS.keys().isdisjoint(settings)
    assert shell("pnpm --version", NODE_EXIT="17").returncode == 17
    assert shell("pnpm --version", HARMONY_PROOT_MANAGED_SHELL="0").returncode == 127

    for name in ("pnpm", "tsc"):
        executable = commands / name
        executable.write_text("#!/bin/bash\nprintf 'custom\\n'\n")
        executable.chmod(0o700)
        assert shell(name).stdout == "custom\n"
        assert shell(f'export PATH={shlex.quote(str(commands))}; {name}', PATH="").stdout == "custom\n"
        executable.unlink()

    result = shell("tsc --noEmit")
    assert result.returncode == 127 and "project root" in result.stderr
    lsp_dir = "lsp-" + "a" * 20
    compiler = carrier / "toolchains" / lsp_dir / "node_modules/typescript"
    for name in ("bin/tsc", "package.json", "lib/tsc.js", "lib/lib.es2022.full.d.ts", "lib/lib.dom.d.ts"):
        source = compiler / name
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text(name)
    manifest = carrier / "dsh/node_modules/@mobile-harness/lsp/workspace-tsc.sha256"
    manifest.parent.mkdir(parents=True)
    generate = runpy.run_path(str(ROOT / "scripts/build/harmonyos_dsh.py"))["workspace_compiler_manifest"]
    manifest.write_bytes(generate(compiler, lsp_dir))
    result = shell("tsc --noEmit")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)[0] == [str(compiler / "bin/tsc"), "--noEmit"]
    (compiler / "lib/lib.dom.d.ts").write_text("damaged")
    assert shell("tsc --noEmit").returncode == 127
    (compiler / "lib/lib.dom.d.ts").write_text("lib/lib.dom.d.ts")
    (carrier / "toolchains" / lsp_dir).rename(carrier / "toolchains" / ("lsp-" + "b" * 20))
    assert shell("tsc --noEmit").returncode == 127
    project = root / "node_modules/typescript/bin/tsc"
    project.parent.mkdir(parents=True)
    project.touch()
    result = shell("tsc --noEmit", NODE_EXIT="21")
    assert result.returncode == 21
    assert json.loads(result.stdout)[0] == ["./node_modules/typescript/bin/tsc", "--noEmit"]


if __name__ == "__main__":
    subprocess.run([sys.executable, str(ROOT / "tests/contract/workspace-python-packaging.py")], check=True)
    with TemporaryDirectory(prefix="mh-workspace-tools-") as directory:
        run(Path(directory))
    print("Verified workspace pnpm and tsc entrypoints")
