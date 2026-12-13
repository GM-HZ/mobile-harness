'use strict';
// Exercise the actual synchronous load hook without starting a profile or invoking tools.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { pathToFileURL, fileURLToPath } = require('node:url');
const root = path.resolve(__dirname, '../../packages/dsh-host');
if (!process.argv[2]) {
  console.error('SKIP host-modules needs the extracted DSH layer');
  process.exit(2);
}
const dsh = path.resolve(process.argv[2], 'node_modules');
const host = fs.readFileSync(path.join(root, 'dsh-native-web.cjs'), 'utf8');

function segment(begin, end) {
  const i = host.indexOf(begin);
  const j = host.indexOf(end, i + begin.length);
  assert.ok(i >= 0 && j > i, begin);
  return host.slice(i, j);
}

const urls = segment('const paths = name', 'const speechEntry =');
const loader = segment('    load(url, context, nextLoad) {', '\n  });\n  const exit =');
const helpers = segment('function replacePinned', 'function quoteShellArgument');
const keys = [...urls.matchAll(/const (\w+Url) = paths/g)].map(match => match[1]);
// Record which module each replacePinned call actually receives. The same
// literal can appear in other packages or in unused lib/types copies.
const trace = new Map();
let activeModule;
function observe(point) {
  if (!trace.has(point)) trace.set(point, new Set());
  trace.get(point).add(activeModule);
}
const transforms = new vm.Script(helpers + urls + `
  const original = replacePinned;
  replacePinned = (source, point, replacement) => {
    observe(point);
    return original(source, point, replacement);
  };` + '\n[({' + loader + '}),{' +
  keys.join(',') + ',httpParserUrl,mcpStdioUrl}]');

for (const appGallery of [false, true]) {
  const [api, modules] = transforms.runInNewContext({
    observe, performance, path, pathToFileURL, dsh, root, home: '/app/home', appGallery, restrictedMode: appGallery,
    booting: false, ptcEnabled: !appGallery, mark() {}, Buffer, WebAssembly: undefined,
    httpParserUrl: pathToFileURL(path.join(dsh, 'undici/lib/dispatcher/client-h1.js')).href,
    mcpStdioUrl: pathToFileURL(path.join(dsh, '@modelcontextprotocol/client/dist/stdio.mjs')).href,
    patchClientH1: require('../../packages/dsh-host/dsh-harmony-http.cjs').patchClientH1,
    liveshareMobile: appGallery ? undefined : require('../../runtime/harmonyos/compat/dsh-harmony-liveshare.cjs'),
  });
  for (const [key, url] of Object.entries(modules)) {
    const source = fs.readFileSync(fileURLToPath(url), 'utf8');
    activeModule = 'dsh/node_modules/' + path.relative(dsh, fileURLToPath(url)).split(path.sep).join('/');
    const result = api.load(url, {}, () => ({source}));
    if (key === 'httpParserUrl') {
      new vm.Script(result.source, {filename: url});
      assert.ok(!result.source.includes('throw new WebAssemblyNotSupportedError()'));
    } else {
      new vm.SourceTextModule(result.source, {identifier: url});
    }
    if (key === 'ptcRegistryUrl') {
      if (appGallery) assert.equal(result.source, source);
      else {
        assert.match(result.source, /await globalThis\.__harmonySharedPtc\.restrict\(/);
        assert.ok(result.source.includes('stateOwner = shareGrant === void 0 && policy?.mode === standingPolicy?.mode ? exec.agent : void 0;'));
      }
    }
  }
  console.error('Verified Host module transforms', {appGallery, modules: Object.keys(modules).length});
}

if (process.argv[3] === '--trace') {
  console.log(JSON.stringify(Object.fromEntries(Array.from(trace, ([point, files]) => [point, [...files]]))));
} else {
  const {entries} = require('../../adaptation/anchors.full.json');
  for (const entry of entries) {
    if (entry.dynamic) continue;
    assert.deepEqual([...(trace.get(entry.anchor) ?? [])], [entry.layerModule], entry.file + '#' + entry.index);
  }
}

// Start with a fresh dispatcher, before any UI test can touch the web globals.
assert.ok(host.indexOf('  installHostFetch(') > host.indexOf('  registerHooks({'));
assert.ok(host.indexOf('  installHostFetch(') < host.indexOf('  const nativePatch ='));
if (typeof WebAssembly === 'undefined') {
  const { installHostFetch } = require('../../packages/dsh-host/dsh-harmony-http.cjs');
  const shim = require('../../vendor/repos/dshm/hostcore/app/fetch-shim.js');
  const key = Symbol.for('undici.globalDispatcher.2');
  assert.equal(globalThis[key], undefined);
  installHostFetch(dsh, shim);
  const undici = require(path.join(dsh, 'undici'));
  assert.ok(undici.getGlobalDispatcher() instanceof undici.Agent);
  const original = undici.getGlobalDispatcher();
  const custom = new undici.Agent();
  undici.setGlobalDispatcher(custom);
  installHostFetch(dsh, shim);
  assert.equal(undici.getGlobalDispatcher(), custom);
  undici.setGlobalDispatcher(original);
  custom.destroy();
}

// Keep the browser and component test globals out of the module hook tests.
for (const file of ['loopback-recovery.cjs', 'settings-navigation.cjs', 'mcp-stdio.mjs']) {
  require('node:child_process').execFileSync(process.execPath, [
    '--jitless', path.join(__dirname, file), process.argv[2],
  ], { stdio: process.argv[3] === '--trace' ? ['ignore', 2, 2] : 'inherit', timeout: 10000 });
}
