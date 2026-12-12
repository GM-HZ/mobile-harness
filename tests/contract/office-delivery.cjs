// Use the production installer against a small, pinned, in-memory archive.
'use strict';
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { EventEmitter } = require('node:events');
const fs = require('node:fs/promises');
const https = require('node:https');
const os = require('node:os');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { createOfficeFactory } = require('../../packages/dsh-host/dsh-harmony-office.cjs');
const { Readable } = require('node:stream');
const { gzipSync } = require('node:zlib');

const original = https.get;
const hash = (data, alg = 'sha256', encoding = 'hex') => createHash(alg).update(data).digest(encoding);
async function run() {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'mh-office-'));
  const assets = path.join(root, 'node_modules/@deepseek-ai/libreoffice-kit-wasm/assets');
  const file = path.join(root, 'mh-office.cjs');
  const tar = Buffer.from('---data---wasm---');
  const bytes = gzipSync(tar);
  const files = {
    'dsoffice.data': {start: 3, size: 4, sha256: hash('data')},
    'dsoffice.wasm': {start: 10, size: 4, sha256: hash('wasm')},
  };
  const lock = {version:'0.2.3', integrity:'sha512-'+hash(bytes,'sha512','base64'),
    compressed:bytes.length, expanded:tar.length, files};
  let requests = 0, status = 200, response = bytes;
  https.get = (url, options, callback) => {
    ++requests;
    assert.equal(url, 'https://registry.npmjs.org/@deepseek-ai/libreoffice-kit-wasm/-/libreoffice-kit-wasm-0.2.3.tgz');
    assert(options.signal);
    callback(Object.assign(Readable.from([response]), {statusCode:status, headers:{}}));
    return new EventEmitter();
  };
  try {
    await fs.mkdir(assets, {recursive:true});
    await fs.copyFile(path.join(__dirname, '../../packages/bundles/mobile-office/prepare.cjs'), file);
    const prepare = require(file);
    assert.equal(requests, 0);
    let starts = 0, reaped = 0;
    const unavailable = Object.assign(new Error('No WASM'), {code:'unavailable'});
    const blocked = createOfficeFactory(root, async () => { throw unavailable; }, () => {}, '', () => prepare(lock));
    await assert.rejects(blocked.createConverter(), {code:'unavailable'});
    assert.equal(requests, 0);
    // A failed preparation must dispose the admitted worker before allowing a retry.
    const factory = createOfficeFactory(root, () => {
      ++starts;
      const child = spawn(process.execPath, ['-e', `
        process.stdin.on('data', input => {
          const {id, method} = JSON.parse(input);
          console.log('MH_OFFICE_RPC ' + JSON.stringify({id, value:method}));
        });
      `], {stdio:['pipe','pipe','pipe']});
      child.runtime = 'native';
      child.once('close', () => ++reaped);
      return child;
    }, () => {}, 'file:///unused', () => prepare(lock));
    status = 302;
    await assert.rejects(factory.createConverter(), /HTTP/);
    assert.equal(starts, 1);
    assert.equal(reaped, 1);
    assert.equal(requests, 1);
    status = 200;
    response = Buffer.concat([bytes, bytes]);
    await assert.rejects(prepare(lock), /Oversized/);
    requests = 0;
    status = 302;
    await assert.rejects(prepare(lock), /HTTP/);
    status = 200;
    response = Buffer.alloc(bytes.length);
    await assert.rejects(prepare(lock), /integrity/);
    response = bytes;
    const wrong = structuredClone(lock);
    wrong.files['dsoffice.wasm'].sha256 = hash('fail');
    await assert.rejects(prepare(wrong), /digest/);
    assert.deepEqual(await fs.readdir(assets), []);
    let notices = 0;
    const notify = () => { notices++; };
    await Promise.all([prepare(lock, notify), prepare(lock, notify)]);
    assert.equal(notices, 1);
    assert.equal(requests, 4);
    status = 503;
    await prepare(lock, notify);
    assert.equal(notices, 1);
    assert.equal(requests, 4);
    const active = await factory.createConverter();
    await active.dispose();
    assert.equal(reaped, 2);
    assert.equal(requests, 4);
    const data = path.join(assets, 'dsoffice.data');
    const wasm = path.join(assets, 'dsoffice.wasm');
    assert.equal(await fs.readFile(data,'utf8'), 'data');
    await fs.writeFile(wasm, 'bad!');
    await assert.rejects(prepare(lock), /HTTP/);
    assert.equal(await fs.readFile(data,'utf8'), 'data');
    status = 200;
    await prepare(lock);
    assert.equal(await fs.readFile(wasm,'utf8'), 'wasm');
    await fs.unlink(wasm);
    await fs.symlink(data,wasm);
    await assert.rejects(prepare(lock), /Invalid/);
    assert.equal(await fs.readFile(data,'utf8'), 'data');
  } finally {
    https.get = original;
    await fs.rm(root,{recursive:true,force:true});
  }
}
run().catch(error => {console.error(error);process.exitCode = 1;});
