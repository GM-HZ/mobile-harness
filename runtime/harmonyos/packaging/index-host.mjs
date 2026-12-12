// Input is the symlink-free final carrier layout, with manifests, display resources and selected ESM sources.
// Parse imports without evaluating application modules or consulting a user profile.
import { existsSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { relative, resolve, dirname } from 'node:path';
import { pathToFileURL } from 'node:url';
import { SourceTextModule } from 'node:vm';

const { createRuntimeResolution, readPluginMeta } = await import(pathToFileURL(process.argv[2]));
const root = process.cwd();
const resolution = await createRuntimeResolution({ installAnchor: resolve('package.json'), home: root });
function local(path) {
  const name = relative(root, path);
  if (name.startsWith('..')) throw new Error('Installation resolved outside carrier');
  return name;
}
const rows = resolution.entries.map(e => [e.name, local(e.packageDir), local(e.declarer), e.version]);
writeFileSync('mh-installation.json', JSON.stringify(rows));

// Precompute only immutable root packages with the pinned DSH reader. A
// package without a core entry point may still be extracting at first launch.
const display = Object.create(null);
for (const [name, dir] of rows) {
  if (!name.startsWith('@deepseek-ai/dsh-') || dir !== 'node_modules/' + name ||
      !existsSync(dir + '/lib/index.js')) continue;
  const parent = pathToFileURL(resolve(dir, 'package.json')).href;
  const meta = readPluginMeta(name, parent);
  if (meta && !meta.error) display[name] = meta;
}
if (!display['@deepseek-ai/dsh-client-ui-layout']?.title?.zh) throw new Error('Missing DSH plugin locales');
writeFileSync('mh-plugin-meta.json', JSON.stringify(display));

const prefix = pathToFileURL(root + '/node_modules/').href;
const files = readdirSync('node_modules', {recursive: true}).sort();
const manifests = new Set(files.filter(name => name.endsWith('/package.json')));
const imports = new Map();
for (const name of files) {
  if (!name.endsWith('.js')) continue;
  let dir = dirname(name);
  while (dir !== '.' && !manifests.has(dir + '/package.json')) dir = dirname(dir);
  if (dir === '.' || JSON.parse(readFileSync('node_modules/' + dir + '/package.json')).type !== 'module') continue;
  const source = readFileSync('node_modules/' + name, 'utf8');
  const module = new SourceTextModule(source, {identifier: name});
  imports.set(name, module.moduleRequests);
}
const edges = Object.create(null);
for (const [name, requests] of imports) {
  for (const {specifier, attributes} of requests) {
    if (!/^(?:\.{1,2}\/|@deepseek-ai\/|@earendil-works\/|zod\b)/.test(specifier) ||
        Object.keys(attributes).length) continue;
    let url;
    try { url = import.meta.resolve(specifier, prefix + name); }
    catch { continue; } // Optional peers still use the runtime resolver.
    const target = url.slice(prefix.length);
    if (url.startsWith(prefix) && imports.has(target)) {
      (edges[name] ??= Object.create(null))[specifier] = target;
    }
  }
}
// DSH's runtime router first chooses the declaring manifest. Only prelink
// that exact installed package after routing, never a profile or linked path.
for (const [specifier, directory, declarer] of rows) {
  if (!declarer.startsWith('node_modules/@deepseek-ai/') || !specifier.startsWith('@deepseek-ai/')) continue;
  const parent = declarer.slice('node_modules/'.length);
  let url;
  try { url = import.meta.resolve(specifier, prefix + parent); }
  catch { continue; }
  const target = url.slice(prefix.length);
  if (url.startsWith(prefix) && ('node_modules/' + target).startsWith(directory + '/') && imports.has(target)) {
    (edges[parent] ??= Object.create(null))[specifier] = target;
  }
}
writeFileSync('mh-esm.json', JSON.stringify(edges));
