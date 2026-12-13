#!/usr/bin/env python3
"""G1: behavior-level contracts for the compat layer (forge/package/liveshare/sharp).

Runs Node fixtures against the modules' public APIs without a device: argument
guards, registry provenance round-trip, export surfaces. Modules that need the
guest Node/audio stack are covered by G2/G3 instead.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COMPAT = ROOT / "runtime/harmonyos/compat"

FIXTURE = r'''
const assert = require('node:assert');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const base = process.env.MH_COMPAT;
const results = [];
function check(id, fn) {
  try { fn(); results.push({ id, ok: true }); }
  catch (error) { results.push({ id, ok: false, error: String(error && error.message || error).slice(0, 300) }); }
}

check('forge-exports', () => {
  const forge = require(path.join(base, 'dsh-harmony-forge.cjs'));
  assert.equal(typeof forge.createGhRunner, 'function');
  assert.equal(typeof forge.startForgeAccountBridge, 'function');
});
check('forge-command-guard', async () => {});
(async () => {
  const forge = require(path.join(base, 'dsh-harmony-forge.cjs'));
  const runner = forge.createGhRunner(() => { throw new Error('launch must not run'); }, value => value);
  const result = await runner('bash', ['-c', 'true'], { env: {}, timeout: 1000, maxBuffer: 1024,
    cancelSignal: new AbortController().signal, onOutput: () => {} });
  check('forge-rejects-non-gh', () => assert.equal(result.shortMessage, 'Harmony Forge requires the packaged GitHub CLI'));
  const aborted = await runner('gh', ['auth', 'status'], { env: {}, timeout: 1000, maxBuffer: 1024,
    cancelSignal: { aborted: true, addEventListener: () => {}, removeEventListener: () => {} }, onOutput: () => {} });
  check('forge-abort', () => assert.equal(aborted.isCanceled, true));

  check('package-exports', () => {
    const module = require(path.join(base, 'dsh-harmony-package.cjs'));
    assert.equal(typeof module.createPackageRunner, 'function');
    assert.equal(typeof module.createRegistryOrigins, 'function');
  });
  check('community-market', () => {
    const { marketModule } = require(path.join(base, 'dsh-harmony-package.cjs'));
    const entry = `if (configuredDesktop || (configured === undefined && officialElectron)) {
      const profileName = configured ?? launched.name;
      const runtime = createOfficialDesktopRuntime(() => hostCtx.get('pluginManager'), profileName, profileDirectory);
      return runtime;
    }`;
    const net = `import { Agent, EnvHttpProxyAgent, fetch as undiciFetch } from 'undici';
releaseHostUndiciDispatcher();
export async function marketFetch(url, given) { return undiciFetch(url, given); }`;
    const root = 'file:///app/profiles/web/node_modules/dshmarket/lib/';
    const host = 'file:///app/node_modules/undici/index.js';
    const adapt = (file, source, jitless = true) =>
      marketModule(root, file, { source: Buffer.from(source) }, host, jitless).source.toString();
    const code = adapt(root + 'index.js?reload=1', entry);
    const run = new Function('configured', 'launched', 'hostCtx', 'createOfficialDesktopRuntime',
      'const configuredDesktop=false, officialElectron=false, profileDirectory=launched.dir;' + code);
    const ctx = { get: key => key === 'pluginManager' ? 42 : null };
    const start = (name, configured) => run(configured, { name, dir: '/current' }, ctx,
      (lookup, profile, dir) => [lookup(), profile, dir]);
    assert.deepEqual(start('web'), [42, 'web', '/current']);
    assert.deepEqual(start('web', 'web'), [42, 'web', '/current']);
    assert.equal(start('web', 'other'), undefined);
    assert.equal(start('other'), undefined);
    const routed = adapt(root + 'net.js', net);
    assert.ok(routed.includes(host) && !routed.includes('releaseHostUndiciDispatcher();'));
    assert.ok(routed.includes('return undiciFetch(url, given)'));
    assert.equal(adapt(root + 'net.js', net, false), net);
    for (const [name, src] of [['index.js', entry], ['net.js', net]]) {
      assert.equal(adapt(root.replace('web/', 'mobile-recovery/') + name, src), src);
      assert.equal(adapt(root.replace('dshmarket/', 'another/') + name, src), src);
      assert.equal(adapt(root + name, src + src), src + src);
      assert.equal(adapt(root + name, 'upstream changed'), 'upstream changed');
    }
  });
  // A failed log sink must not release the profile lock while pnpm can still write.
  {
    const { createPackageRunner } = require(path.join(base, 'dsh-harmony-package.cjs'));
    const { EventEmitter } = require('node:events');
    const { PassThrough } = require('node:stream');
    const dir = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'mh-runner-')));
    const child = Object.assign(new EventEmitter(), {
      exitCode: null, signalCode: null, stdout: new PassThrough(), stderr: new PassThrough(),
      kill(signal) {
        setImmediate(() => {
          this.signalCode = signal;
          this.stderr.end();
          this.emit('exit', null, signal);
        });
      },
    });
    try {
      const run = createPackageRunner(path.dirname(path.dirname(dir)), path.dirname(dir), () => child);
      const task = run('pnpm', ['add', 'example'], {cwd: dir, stdin: 'ignore', stdout: {file: dir}});
      const failure = await task.catch(error => error);
      check('package-io-reap', () => {
        assert.equal(failure.code, 'EISDIR');
        assert.equal(child.signalCode, 'SIGTERM');
      });
    } finally {
      fs.rmdirSync(dir);
    }
  }
  check('mcp-local-cli', () => {
    const { mcpCommand } = require(path.join(base, 'dsh-harmony-package.cjs'));
    const cwd = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'mh-mcp-')));
    try {
      const dir = path.join(cwd, 'node_modules/@org/demo');
      fs.mkdirSync(dir, { recursive: true });
      const manifest = (bin, name = '@org/demo') => fs.writeFileSync(path.join(dir, 'package.json'),
        JSON.stringify({ name, version: '1.2.3', bin }));
      fs.writeFileSync(path.join(dir, 'run.cjs'), '');
      manifest({ demo: 'run.cjs', another: './unrelated.js' });
      const args = ['-y', '@org/demo@1.2.3', 'a $() b', '--port', '1'];
      const expected = ['/bin/node', './node_modules/@org/demo/run.cjs', ...args.slice(2)];
      assert.deepStrictEqual(mcpCommand('npx', args, cwd), expected);
      manifest('./run.cjs');
      assert.deepStrictEqual(mcpCommand('npx', ['@org/demo', ...args.slice(2)], cwd), expected);
      assert.deepStrictEqual(mcpCommand('node', args, cwd), ['node', ...args]);
      assert.deepStrictEqual(mcpCommand('python3', args, cwd), ['python3', ...args]);
      for (const spec of ['../demo', '@org/demo@2.0.0', '@org/demo@latest', '-p', 'missing', 'https://host/a']) {
        assert.throws(() => mcpCommand('npx', [spec], cwd), /鸿蒙 MCP/);
      }
      assert.throws(() => mcpCommand('uvx', ['server'], cwd), /python3/);
      manifest('run.cjs', '@org/wrong');
      assert.throws(() => mcpCommand('npx', args, cwd), /node_modules/);
      fs.symlinkSync('run.cjs', path.join(dir, 'linked'));
      for (const bin of ['../run.cjs', '/bin/node', 'linked', { one: 'a', two: 'b' }]) {
        manifest(bin);
        assert.throws(() => mcpCommand('npx', args, cwd), /bin/);
      }
    } finally {
      fs.rmSync(cwd, { recursive: true, force: true });
    }
  });
  check('package-registry-roundtrip', () => {
    const module = require(path.join(base, 'dsh-harmony-package.cjs'));
    const home = fs.mkdtempSync(path.join(os.tmpdir(), 'mh-registry-'));
    const profile = path.join(home, 'profiles', 'web');
    fs.mkdirSync(profile, { recursive: true });
    const marks = [];
    const origins = module.createRegistryOrigins(home, (name, data) => marks.push([name, data]));
    assert.equal(origins.read(profile, 'left-pad', '1.3.0'), undefined);
    origins.record(profile, 'left-pad', '1.3.0', 'https://registry.npmjs.org');
    assert.equal(origins.read(profile, 'left-pad', '1.3.0'), 'https://registry.npmjs.org');
    assert.equal(origins.read(profile, 'left-pad', '9.9.9'), undefined);
    origins.record(profile, 'left-pad', '1.3.0', 'ftp://registry.example');
    assert.equal(origins.read(profile, 'left-pad', '1.3.0'), 'https://registry.npmjs.org');
    origins.forget(profile, 'left-pad');
    assert.equal(origins.read(profile, 'left-pad', '1.3.0'), undefined);
    fs.rmSync(home, { recursive: true, force: true });
  });

  check('liveshare-exports', () => {
    const module = require(path.join(base, 'dsh-harmony-liveshare.cjs'));
    for (const name of ['createTunnelLauncher', 'createSharedPtcPolicy', 'addViewerUploads', 'patchFileUploads', 'patchFileUploadSchemas']) {
      assert.equal(typeof module[name], 'function', name);
    }
  });
  check('sharp-exports', () => {
    const module = require(path.join(base, 'dsh-harmony-sharp.cjs'));
    assert.equal(typeof module.createSharp, 'function');
  });
  check('boot-cache-exports', () => {
    const module = require(path.join(base, 'dsh-boot-cache.cjs'));
    assert.equal(typeof module.installBootCache, 'function');
  });
  process.stdout.write('CONTRACTS ' + JSON.stringify(results) + '\n');
  process.exit(results.some(row => !row.ok) ? 1 : 0);
})().catch(error => { console.error(error); process.exit(1); });
'''


def main():
    subprocess.run(["node", str(ROOT / "tests/contract/guest-memory-usage.cjs")], check=True)
    # Require the adapter during worker bootstrap, matching the packaged guest.
    subprocess.run(["node", str(ROOT / "tests/contract/guest-stdio.cjs")], check=True,
                   env={**os.environ, "NODE_OPTIONS": '--require="' + str(COMPAT / "guest-stdio.cjs") + '"'},
                   timeout=20)
    result = subprocess.run(["node", "-e", FIXTURE], capture_output=True, text=True,
                            env={**os.environ, "MH_COMPAT": str(COMPAT)})
    output = result.stdout + result.stderr
    line = next((row for row in result.stdout.splitlines() if row.startswith("CONTRACTS ")), None)
    if not line:
        print("FAIL compat contracts produced no result:\n" + output[-1200:], file=sys.stderr)
        return 1
    results = json.loads(line[len("CONTRACTS "):])
    for row in results:
        print(f"  {'OK  ' if row['ok'] else 'FAIL'} {row['id']}" + (f": {row['error']}" if not row['ok'] else ""))
    passed = sum(1 for row in results if row["ok"])
    print(f"G1 compat contracts: {passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
