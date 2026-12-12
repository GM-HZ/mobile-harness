// Run the actual self installer without network, account, or user profile.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { EventEmitter } from 'node:events';
import fs from 'node:fs/promises';
import https from 'node:https';
import { syncBuiltinESMExports } from 'node:module';
import os from 'node:os';
import path from 'node:path';
import { Readable } from 'node:stream';
import { pathToFileURL } from 'node:url';
import { gzipSync } from 'node:zlib';

const root = await fs.mkdtemp(path.join(os.tmpdir(), 'mh-lsp-'));
const original = https.get;
const hash = body => createHash('sha256').update(body).digest('hex');
const source = Buffer.from('export const marker = true;');
function archive(name) {
  const tar = Buffer.alloc(2048);
  tar.write(name);
  tar.write(source.length.toString(8).padStart(11, '0'), 124);
  tar[156] = 48;
  source.copy(tar, 512);
  return gzipSync(tar);
}
let calls = 0;
let data = archive('package/lib/index.js');
let status = 200;
https.get = (url, options, onResponse) => {
  assert.equal(url, 'https://registry.npmjs.org/pyright/-/pyright-1.1.414.tgz');
  assert.ok(options.signal);
  ++calls;
  onResponse(Object.assign(Readable.from([data]), { statusCode: status, headers: {} }));
  return new EventEmitter();
};
syncBuiltinESMExports();
try {
  const bundle = path.join(root, 'dsh/node_modules/@mobile-harness/lsp');
  await fs.mkdir(bundle, { recursive: true });
  const file = path.join(bundle, 'prepare.mjs');
  await fs.copyFile(new URL('../../packages/bundles/mobile-lsp/prepare.mjs', import.meta.url), file);
  async function load(directory, edit) {
    const integrity = 'sha512-' + createHash('sha512').update(data).digest('base64');
    const pkg = { name: 'pyright', version: '1.1.414', integrity, runtime: { 'lib/index.js': hash(source) } };
    if (edit) {
      pkg.cliEdit = edit;
      pkg.runtime = { 'lib/cli.mjs': hash('export const marker = false;') };
    }
    await fs.writeFile(path.join(bundle, 'delivery.json'), JSON.stringify({directory, packages: [pkg]}));
    return import(pathToFileURL(file).href + '?' + directory);
  }
  const {prepare} = await load('test');
  const signal = new AbortController().signal;
  const output = path.join(root, 'toolchains/test/node_modules/pyright/lib/index.js');
  const valid = data;
  data = Buffer.from('bad');
  await assert.rejects(prepare(signal), /integrity/);
  assert.deepEqual(await fs.readdir(path.join(root, 'toolchains')), []);
  data = valid;
  await Promise.all([prepare(signal), prepare(signal)]);
  await prepare(signal);
  assert.equal(calls, 2);
  assert.deepEqual(await fs.readFile(output), source);
  await fs.writeFile(output, 'damaged');
  await prepare(signal);
  assert.equal(calls, 3);
  assert.deepEqual(await fs.readFile(output), source);
  const next = await load('next');
  status = 302;
  await assert.rejects(next.prepare(signal), /unavailable/);
  status = 200;
  data = archive('package/../escape.js');
  await assert.rejects((await load('escape')).prepare(signal), /Invalid npm path/);
  assert.deepEqual(await fs.readdir(path.join(root, 'toolchains')), ['test']);
  assert.deepEqual(await fs.readFile(output), source);
  data = archive('package/lib/cli.mjs');
  for (const [name, after, reason] of [['missing', 'false', /Unexpected/], ['bad', 'null', /Incomplete/]]) {
    const current = await load(name, { before: name === 'missing' ? 'absent' : 'true', after });
    await assert.rejects(current.prepare(signal), reason);
  }
  assert.deepEqual(await fs.readdir(path.join(root, 'toolchains')), ['test']);
  const cli = await load('worker', {before: 'true', after: 'false'});
  await cli.prepare(signal);
  assert.equal(await fs.readFile(path.join(root, 'toolchains/worker/node_modules/pyright/lib/cli.mjs'), 'utf8'),
    'export const marker = false;');
  await assert.rejects(async () => cli.prepare(AbortSignal.abort()), {name: 'AbortError'});
} finally {
  https.get = original;
  syncBuiltinESMExports();
  await fs.rm(root, {recursive: true, force: true});
}
