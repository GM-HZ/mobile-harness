"""Exercise the packaged layout with Node's ESM and CommonJS resolvers."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import runpy
import subprocess

root = Path(__file__).resolve().parents[2]
build = runpy.run_path(str(root / "scripts/build/harmonyos_dsh.py"))
lock = json.loads((root / "runtime/harmonyos/dsh/package-lock.json").read_text())["packages"]
owners = build["scoped_zod_owners"](lock)
assert len(owners) == 67 and "dsh-experimental-cua-macos" not in owners
sample = "node_modules/@deepseek-ai/" + owners[0] + "/node_modules/zod"
for key in ("version", "integrity"):
    changed = {**lock, sample: {**lock[sample], key: "different"}}
    try:
        build["scoped_zod_owners"](changed)
    except ValueError:
        continue
    raise AssertionError(f"mixed Zod {key} must fail packaging")

with TemporaryDirectory() as tmp:
    app = Path(tmp) / "dsh"
    scope = app / "node_modules/@deepseek-ai"
    for owner in owners:
        folder = scope / owner / "lib"
        folder.mkdir(parents=True)
        (folder / "check.mjs").write_text("""
import { createRequire } from 'node:module';
import zod from 'zod';
export default [zod, createRequire(import.meta.url)('zod')];
""")
    for name, version in (("node_modules/zod", "4.6.7"), (sample, "4.6.6")):
        target = build["layer_path"]("dsh/" + name + "/index.js", owners)
        path = Path(tmp) / target
        path.parent.mkdir(parents=True)
        path.write_text("module.exports = {version: '" + version + "'};")
    for owner in owners[1:]:
        name = f"dsh/node_modules/@deepseek-ai/{owner}/node_modules/zod/index.js"
        assert build["layer_path"](name, owners) is None
        assert build["layer_path"](name.replace('/zod/', '/other/'), owners) == name.replace('/zod/', '/other/')
    subprocess.run(["node", "--input-type=module", "-e", """
import assert from 'node:assert/strict';
import outer from 'zod';
const copies = new Set();
for (const owner of JSON.parse(process.argv[1])) {
  const {default: [esm, cjs]} = await import('./node_modules/@deepseek-ai/' + owner + '/lib/check.mjs');
  assert.equal(esm.version, '4.6.6');
  assert.equal(esm, cjs);
  copies.add(esm);
}
assert.equal(copies.size, 1);
assert.equal(outer.version, '4.6.7');
""", json.dumps(owners)], cwd=app, check=True)
