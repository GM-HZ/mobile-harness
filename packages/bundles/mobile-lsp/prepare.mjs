// Self only. The package manager awaits this before writing the enabled bundle list.
import { createHash } from 'node:crypto';
import fs from 'node:fs/promises';
import { get } from 'node:https';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { gunzip } from 'node:zlib';
import { promisify } from 'node:util';

const inflate = promisify(gunzip);
const maxBytes = 6 * 1024 * 1024;
const root = fileURLToPath(new URL('../../../../toolchains', import.meta.url));
const lock = JSON.parse(await fs.readFile(new URL('delivery.json', import.meta.url), 'utf8'));
const destination = path.join(root, lock.directory);
let pending;

async function download(pkg, signal) {
  const url = 'https://registry.npmjs.org/' + pkg.name + '/-/' + pkg.name + '-' + pkg.version + '.tgz';
  const response = await new Promise((resolve, reject) => {
    get(url, { signal }, resolve).once('error', reject);
  });
  if (response.statusCode !== 200 || Number(response.headers['content-length']) > maxBytes) {
    response.destroy();
    throw new Error('LSP download unavailable: ' + pkg.name);
  }
  let size = 0;
  const parts = [];
  for await (const chunk of response) {
    if ((size += chunk.length) > maxBytes) throw new Error('LSP archive too large');
    parts.push(chunk);
  }
  return Buffer.concat(parts);
}

// Only the three pinned npm archives: regular ustar files, no links, scripts or native addons.
async function unpack(pkg, bytes, folder, signal) {
  if (bytes.length > maxBytes || 'sha512-' + createHash('sha512').update(bytes).digest('base64') !== pkg.integrity) {
    throw new Error('LSP integrity check failed: ' + pkg.name);
  }
  const tar = await inflate(bytes, { maxOutputLength: 32 * 1024 * 1024 });
  const field = (at, length) => tar.toString('utf8', at, at + length).split('\0', 1)[0];
  const directories = new Set();
  for (let i = 0; i + 512 <= tar.length && tar[i];) {
    signal.throwIfAborted();
    const prefix = field(i + 345, 155);
    const name = (prefix ? prefix + '/' : '') + field(i, 100);
    const size = Number.parseInt(field(i + 124, 12), 8);
    const type = tar[i + 156];
    const body = i + 512;
    i = body + Math.ceil(size / 512) * 512;
    if (!Number.isSafeInteger(size) || size < 0 || i > tar.length) throw new Error('Invalid npm entry');
    if (type === 53) continue; // directory
    if (type !== 48 || !/^package\/[a-zA-Z0-9_.+@/-]+$/.test(name) ||
        name.split('/').some(part => !part || part === '..' || part === '.')) throw new Error('Invalid npm path');
    if (name.endsWith('.map')) continue;
    const target = path.join(folder, name.slice(8));
    const parent = path.dirname(target);
    if (!directories.has(parent)) {
      await fs.mkdir(parent, { recursive: true, mode: 0o700 });
      directories.add(parent);
    }
    let content = tar.subarray(body, body + size);
    // Only after archive verification. The final CLI hash must match the
    // package patched on the build machine before we publish anything.
    if (name === 'package/lib/cli.mjs' && pkg.cliEdit) {
      const { before, after } = pkg.cliEdit;
      const parts = content.toString('utf8').split(before);
      if (parts.length !== 2) throw new Error('Unexpected TypeScript server source');
      content = Buffer.from(parts.join(after));
    }
    await fs.writeFile(target, content, { mode: 0o600, flag: 'wx' });
  }
}

async function directDirectory(dir) {
  const info = await fs.lstat(dir);
  if (!info.isDirectory()) throw new Error('Invalid LSP directory');
}

async function complete(dir) {
  try {
    await directDirectory(dir);
    await directDirectory(path.join(dir, 'node_modules'));
    for (const pkg of lock.packages) {
      const folder = path.join(dir, 'node_modules', pkg.name);
      await directDirectory(folder);
      for (const [name, hash] of Object.entries(pkg.runtime)) {
        const target = path.join(folder, name);
        if (!(await fs.lstat(target)).isFile() ||
            createHash('sha256').update(await fs.readFile(target)).digest('hex') !== hash) return false;
      }
    }
    return true;
  } catch (e) {
    if (e.code === 'ENOENT') return false;
    throw e;
  }
}

async function install(signal) {
  await fs.mkdir(root, { recursive: true, mode: 0o700 });
  await directDirectory(root);
  if (await complete(destination)) return;
  // Three bounded transfers can overlap. Inflate and write only one package at a time.
  const stage = await fs.mkdtemp(path.join(root, '.install-'));
  const stop = new AbortController();
  try {
    const transfer = AbortSignal.any([signal, stop.signal]);
    const archives = await Promise.all(lock.packages.map(pkg => download(pkg, transfer)));
    for (const [index, pkg] of lock.packages.entries()) {
      signal.throwIfAborted();
      await unpack(pkg, archives[index], path.join(stage, 'node_modules', pkg.name), signal);
    }
    if (!await complete(stage)) throw new Error('Incomplete language servers');
    signal.throwIfAborted();
    // An interrupted or damaged installation cannot mask a verified replacement.
    const stale = stage + '.old';
    let moved = false;
    try {
      await fs.rename(destination, stale);
      moved = true;
    } catch (e) {
      if (e.code !== 'ENOENT') throw e;
    }
    try {
      await fs.rename(stage, destination);
    } catch (e) {
      if (moved) await fs.rename(stale, destination);
      throw e;
    }
    if (moved) await fs.rm(stale, { recursive: true, force: true });
  } finally {
    stop.abort();
    await fs.rm(stage, { recursive: true, force: true });
  }
}

export function prepare(signal) {
  signal.throwIfAborted();
  return pending ??= install(AbortSignal.any([signal, AbortSignal.timeout(120000)]))
    .finally(() => { pending = undefined; });
}
