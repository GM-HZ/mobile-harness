// Exercise the real private loopback server, including rejection and failure cleanup.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');
const {probe} = require('../../packages/bundles/mobile-office/arkweb.cjs');

async function test() {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'mh-office-loop-'));
  try {
    for (const ok of [false, true]) {
      const pending = probe(dir);
      let file;
      for (let i = 0; i < 100 && !file; i++) {
        file = (await fs.readdir(dir)).find(n => n.endsWith('.web'));
        if (!file) await new Promise(resolve => setTimeout(resolve, 10));
      }
      const url = await fs.readFile(path.join(dir, file), 'utf8');
      const page = await fetch(url);
      assert.equal(page.headers.get('cross-origin-opener-policy'), 'same-origin');
      assert.equal(page.headers.get('cross-origin-embedder-policy'), 'require-corp');
      assert.equal(page.headers.get('cache-control'), 'no-store');
      assert.doesNotMatch(page.headers.get('content-security-policy'), /'unsafe-eval'/);
      const worker = await fetch(url + 'worker.js');
      assert.doesNotMatch(worker.headers.get('content-security-policy'), /'unsafe-eval'/);
      assert.equal((await fetch(new URL('/input', url))).status, 404);
      for (const name of ['dsoffice.wasm', 'input', 'document', 'unknown']) {
        assert.equal((await fetch(url+name)).status, 404);
      }
      const post = (body, origin) => fetch(url+'probe', {method:'POST', body, headers:{origin}});
      assert.equal((await post('42','https://example.invalid')).status, 403);
      const done = ok ? pending : assert.rejects(pending);
      await post(ok ? '42' : '0', new URL(url).origin);
      await done;
      assert.deepEqual(await fs.readdir(dir), []);
    }
  } finally { await fs.rm(dir, {recursive:true, force:true}); }
}
test().catch(e => {console.error(e);process.exitCode = 1;});
