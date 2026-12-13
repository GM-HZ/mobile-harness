'use strict';
// Use the shipped controller and an in-process generation source. No model, no real network.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const modules = path.resolve(process.argv[2], 'node_modules');
const yaml = require(path.join(modules, 'yaml'));
const { apply } = require(path.join(modules, '@deepseek-ai/dsh-client-connection/lib/client.node.js'));
const file = process.argv[3] || path.resolve(__dirname, '../../packages/bundles/mobile/dsh-client.patch.yml');
const patches = yaml.parse(fs.readFileSync(file, 'utf8')).filter(item => item.id === 'connection');
const recovery = patches[0]?.config?.recovery;
const subscriptions = new Set();
let handle;
globalThis.window = { navigator: {onLine:false}, location: new URL('http://127.0.0.1:19592/'),
  addEventListener: type => subscriptions.add(type), removeEventListener: type => subscriptions.delete(type) };
apply({provide(name, value) {assert.equal(name, 'connection'); handle = value;}}, {recovery:{get: () => recovery ?? {}}});
assert.equal(handle.isLoopback, true);
let opens = 0;
handle.registerGenerationSource((signal, ready) => {
  ++opens;
  return new Promise(resolve => {
    signal.addEventListener('abort', () => resolve(), {once:true});
    ready({instanceId:'fixture'});
  });
});
const tick = () => new Promise(resolve => setImmediate(resolve));
async function check() {
  const owner = handle.start({});
  try {
    await tick();
    assert.equal(opens, 1, 'a disconnected uplink cannot suppress the local connection');
    assert.equal(subscriptions.size, 0);
    handle.reconnect();
    await tick();
    await tick();
    assert.equal(opens, 2, 'reconnect must open exactly one replacement generation');
    assert.deepEqual(patches, [{id:'connection',config:{recovery:{followBrowserNetwork:false}}}]);
  } finally {
    owner.stop();
    delete globalThis.window;
  }
}
check().then(() => console.log('loopback recovery passed')).catch(err => {console.error(err);process.exitCode = 1;});
