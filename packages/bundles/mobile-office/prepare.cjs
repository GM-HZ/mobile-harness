// Installed next to the self carrier manifest. No registry metadata, install
// scripts or archive paths are used. Only the signed lock selects output bytes.
'use strict';
const { createHash } = require('node:crypto');
const fs = require('node:fs');
const { get } = require('node:https');
const path = require('node:path');
const { pipeline } = require('node:stream/promises');
const { createGunzip } = require('node:zlib');
const files = fs.promises;

const root = path.join(__dirname, 'node_modules/@deepseek-ai/libreoffice-kit-wasm/assets');
const names = ['dsoffice.data', 'dsoffice.wasm'];
let pending;

async function valid(file, expected) {
  try {
    const meta = await files.lstat(file);
    if (!meta.isFile()) throw new Error('Invalid Office resource');
    if (meta.size !== expected.size) return false;
    const digest = createHash('sha256');
    for await (const chunk of fs.createReadStream(file)) digest.update(chunk);
    return digest.digest('hex') === expected.sha256;
  } catch (error) {
    if (error.code === 'ENOENT') return false;
    throw error;
  }
}

async function download(archive, lock, signal) {
  const url = 'https://registry.npmjs.org/@deepseek-ai/libreoffice-kit-wasm/-/libreoffice-kit-wasm-' + lock.version + '.tgz';
  const response = await new Promise((resolve, reject) => get(url, {signal}, resolve).once('error', reject));
  if (response.statusCode !== 200) {
    response.destroy();
    throw new Error('Office download HTTP ' + response.statusCode);
  }
  let size = 0;
  const digest = createHash('sha512');
  await pipeline(response, async function* (source) {
    for await (const chunk of source) {
      if ((size += chunk.length) > lock.compressed) throw new Error('Oversized Office archive');
      digest.update(chunk);
      yield chunk;
    }
  }, fs.createWriteStream(archive, {flags:'wx', mode:0o600}), {signal});
  if (size !== lock.compressed || 'sha512-' + digest.digest('base64') !== lock.integrity) {
    throw new Error('Office archive integrity check failed');
  }
}

// Use the two fixed, build-verified ranges in the pinned uncompressed tar.
// Streaming avoids allocating the full 145 MiB payload in the Host.
async function extract(archive, stage, lock, signal) {
  let offset = 0;
  const handles = new Map();
  try {
    for (const name of names) handles.set(name, await files.open(path.join(stage, name), 'wx', 0o600));
    await pipeline(fs.createReadStream(archive), createGunzip({chunkSize: 128 * 1024}), async source => {
      for await (const chunk of source) {
        const end = offset + chunk.length;
        if (end > lock.expanded) throw new Error('Oversized Office contents');
        for (const [name, handle] of handles) {
          const {start, size} = lock.files[name];
          const from = Math.max(start, offset), to = Math.min(start + size, end);
          if (from < to) await handle.writeFile(chunk.subarray(from - offset, to - offset));
        }
        offset = end;
      }
    }, {signal});
    if (offset !== lock.expanded) throw new Error('Incomplete Office archive');
  } finally {
    await Promise.all([...handles.values()].map(handle => handle.close()));
  }
}

async function install(lock, notify) {
  if (!(await files.lstat(root)).isDirectory()) throw new Error('Invalid Office asset directory');
  const missing = [];
  for (const name of names) {
    if (!await valid(path.join(root, name), lock.files[name])) missing.push(name);
  }
  if (!missing.length) return 'cached';
  const signal = AbortSignal.timeout(180000);
  const stage = await files.mkdtemp(path.join(root, '.install-'));
  try {
    const archive = path.join(stage, 'engine.tgz');
    notify?.();
    await download(archive, lock, signal);
    await extract(archive, stage, lock, signal);
    for (const name of names) {
      if (!await valid(path.join(stage, name), lock.files[name])) throw new Error('Office resource digest mismatch');
    }
    signal.throwIfAborted();
    // Replace only missing or damaged assets. No converter can start until
    // both are ready. After interruption the next request rechecks both.
    for (const name of missing) await files.rename(path.join(stage, name), path.join(root, name));
    return 'installed';
  } finally {
    await files.rm(stage, {recursive:true, force:true});
  }
}

module.exports = (lock, notify) => pending ??= install(lock, notify).finally(() => { pending = undefined; });
