// Run against a freshly assembled dsh/ tree (with node_modules), without a profile.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const root = resolve(process.argv[2]);
const baseUrl = pathToFileURL(resolve(root, 'package.json')).href;
const require = createRequire(baseUrl);
const load = name => import(pathToFileURL(resolve(root, 'node_modules/@deepseek-ai', name, 'lib/index.js')));
const { formatFetchOutput } = await load('dsh-tool-web');
const domLoaded = () => Object.keys(require.cache).some(key => key.includes('/@mixmark-io/domino/'));
function render(kind, content) {
  return formatFetchOutput({ url:'https://example.invalid/', statusCode:200, body:{kind, content} }, 4096);
}
assert.match(render('text', 'plain text'), /plain text/);
assert.equal(domLoaded(), false);
for (let i = 0; i < 2; i++) {
  const result = render('html', '<script>hidden</script><p>visible</p><table><tr><th>A</th></tr><tr><td>B</td></tr></table>');
  assert.match(result, /visible/);
  assert.match(result, /\| A +\|/);
  assert.doesNotMatch(result, /hidden|omitted/);
}
assert.equal(domLoaded(), true);

const { SettingsForms } = await load('dsh-settings');
const { default: z } = await import(pathToFileURL(resolve(root, 'node_modules/@deepseek-ai/schemastery/lib/index.mjs')));
const schema = z.object({ value:z.string().volatile() });
const entry = {id:'one', options:{id:'demo', config:{}}, fiber:{uid:1, ctx:{}, state:2, runtime:{Config:schema}}};
let entries = [entry], projected = 0;
const events = [];
const editor = {entries:() => entries, configuration() { projected++; return []; }};
const forms = Object.assign(Object.create(SettingsForms.prototype), {
  ownerContext:{configEditor:editor, emit:(...args) => events.push(args)},
  revisions:new Map(), presentations:new Map()
});
forms.describe(undefined, true);
forms.describe(undefined, true);
entry.options.config.value = 'changed';
forms.describe(undefined, true);
entries = [];
forms.describe(undefined, true);
assert.deepEqual(events, [0, 1, 2].map(n => ['settings/document-updated', 'demo', n]));
assert.equal(projected, 0);
forms.describe({redactSecrets:true});
assert.equal(projected, 1);

const { apply } = await load('dsh-typert-loader');
const installed = [], listeners = {};
const row = (name, disabled) => ({options:{name}, fiber:{}, disabled});
entries = [row('active', false), row('inactive', true), row('active', true)];
let scans = 0;
await apply({
  baseUrl, effect() {}, on(name, fn) { listeners[name] = fn; },
  loader:{entries() { scans++; return entries; }},
  get() { return {packageOf(name) { installed.push(name); return {manifest:{name}}; }}; }
}, {packages:[]});
assert.equal(scans, 1);
assert.deepEqual(installed, ['active']);
entries[1].disabled = false;
listeners['internal/plugin']({entry:entries[1]});
await Promise.resolve();
assert.deepEqual(installed, ['active', 'inactive']);
console.log('HTML, settings revision and initial/live contributor contracts passed');
