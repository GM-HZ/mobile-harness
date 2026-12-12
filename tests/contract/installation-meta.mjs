// Run with the build Node and --expose-internals against an extracted regular HAP.
import assert from 'node:assert/strict';
import { existsSync, mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

if (!process.argv[2] || !existsSync(join(process.argv[2], 'node_modules/@deepseek-ai/dsh-app-boot/lib/index.js'))) {
  console.error('SKIP installation-meta needs an extracted DSH tree');
  process.exit(2);
}
const root = resolve(process.argv[2]);
const {PluginPackages, readPluginMeta} = await import(pathToFileURL(
  join(root, 'node_modules/@deepseek-ai/dsh-app-boot/lib/index.js')));
const display = JSON.parse(readFileSync(join(root, 'mh-plugin-meta.json'), 'utf8'));
const service = Object.create(PluginPackages.prototype);
const anchor = pathToFileURL(join(root, 'package.json')).href;
service.interception = {packageDir: name => join(root, 'node_modules', name)};
for (const [name, expected] of Object.entries(display)) {
  assert.deepEqual(readPluginMeta(name, anchor), expected, name);
  const result = service.metaOf(name, anchor);
  assert.deepEqual(result, expected, name);
  assert.notEqual(result, service.metaOf(name, anchor));
}

const name = '@deepseek-ai/dsh-client-ui-layout';
assert.ok(display[name].title.zh);
const profile = mkdtempSync(join(tmpdir(), 'mh-meta-'));
try {
  const dir = join(profile, 'node_modules', name);
  mkdirSync(dir, {recursive: true});
  const base = pathToFileURL(join(profile, 'package.json')).href;
  service.interception = {packageDir: () => dir};
  for (const description of ['profile', 'updated']) {
    writeFileSync(join(dir, 'package.json'), JSON.stringify({name, description}));
    const live = service.metaOf(name, base);
    assert.deepEqual(live, readPluginMeta(name, base));
    assert.equal(live.description, description);
  }
  assert.equal(service.metaOf(name + '/unlisted', base), undefined);
} finally {
  rmSync(profile, {recursive: true, force: true});
}
console.log('Verified shipped display metadata, profile shadowing and live edits:', Object.keys(display).length);
