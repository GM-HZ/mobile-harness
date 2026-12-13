'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const { stripTypeScriptTypes } = require('node:module');
const path = require('node:path');
const folder = path.resolve(__dirname, '../../apps/harmonyos/entry/src/main/ets');
const source = fs.readFileSync(process.argv[2] || path.join(folder, 'runtime/WebMemory.ets'), 'utf8')
  .replace(/^import .*$/gm, '').replace('export class', 'class');
let now = 60000, ready = false, scheduled, fail = false;
const trims = [];
const MemoryLevel = { MEMORY_LEVEL_UI_HIDDEN:3, MEMORY_LEVEL_CRITICAL:2, MEMORY_LEVEL_BACKGROUND_CRITICAL:6 };
const WebMemory = vm.runInNewContext(stripTypeScriptTypes(source) + '\nWebMemory', {
  AbilityConstant: {MemoryLevel}, Date: {now: () => now}, hilog: {info() {}, warn() {}},
  setTimeout(fn, ms) { assert.equal(ms, 2500); scheduled = fn; return 1; },
  clearTimeout() { scheduled = undefined; },
  webview: {
    PressureLevel: {MEMORY_PRESSURE_LEVEL_MODERATE:1, MEMORY_PRESSURE_LEVEL_CRITICAL:2},
    WebviewController: {trimMemoryByPressureLevel(level) {
      if (fail) throw Error('unsupported');
      trims.push(level);
    }},
  },
});
const run = (elapsed = 2500) => { now += elapsed; const callback = scheduled; scheduled = undefined; callback(); };
const policy = new WebMemory(() => ready);
policy.background();
policy.pressure(2);
assert.ok(!scheduled && !trims.length);
ready = true;
policy.background();
assert.ok(scheduled);
const cancelled = scheduled;
policy.cancel();
assert.ok(!scheduled);
policy.background();
cancelled();
assert.deepEqual(trims, []);
run(11024); // The timer resumed only 14 ms before the foreground callback on Mate 60.
assert.deepEqual(trims, []);
policy.background();
ready = false;
run();
assert.deepEqual(trims, []);
ready = true;
policy.background();
policy.pressure(3);
run();
policy.background();
assert.ok(!scheduled);
policy.pressure(6);
assert.deepEqual(trims, [2,2]);
now += 31000;
policy.background();
assert.ok(!scheduled);
now += 30000;
policy.background();
assert.ok(scheduled);
policy.pressure(1);
assert.ok(!scheduled);
fail = true;
policy.pressure(2);
assert.deepEqual(trims, [2,2,1]);
