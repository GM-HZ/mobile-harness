// Exercise production ArkTS and Host callbacks without an emulator or a model.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { stripTypeScriptTypes } = require('node:module');
const ets = path.resolve(__dirname, '../../apps/harmonyos/entry/src/main/ets');
const read = name => fs.readFileSync(path.join(ets, name + '.ets'), 'utf8');
const origin = 'http://127.0.0.1:19592';
const logger = { info() {}, warn() {} };

async function activity() {
  const handlers = {};
  let cleanup, active = true, timer, runs = 0, heap = 100;
  const sandbox = {
    exports: {}, __dirname, performance, console,
    require(name) {
      if (name === 'node:path') return path;
      assert.equal(name, 'node:fs');
      return {
        writeFileSync(file, data, options) {
          assert.equal(path.basename(file), 'mh-active-turn');
          assert.equal(data, '');
          assert.equal(options.flag, 'wx');
          active = true;
        },
        unlinkSync() { active = false; },
      };
    },
    __mhCollectIdle: async options => { assert.equal(options.execution, 'async'); ++runs; },
    process: { memoryUsage: () => ({ heapUsed: heap * 1024 * 1024 }) },
    setTimeout(fn, delay) { timer = { fn, delay, unref() {} }; return timer; },
    clearTimeout() { timer = null; },
  };
  vm.runInNewContext(fs.readFileSync(path.resolve(__dirname, '../../packages/dsh-host/dsh-harmony-activity.cjs'), 'utf8'), sandbox);
  assert.equal(sandbox.__mhCollectIdle, undefined);
  sandbox.exports.apply({ on(event, fn) { handlers[event] = fn; }, effect(fn) { cleanup = fn(); } });
  assert.equal(active, false);
  const send = (id, type, turn) => handlers['session/event']({ id }, { type, data: { turn } });
  const first = timer;
  send('a', 'turn/start', 2);
  assert.ok(active && !timer);
  await first.fn();
  assert.equal(runs, 0);
  send('b', 'turn/start', 1);
  send('a', 'turn/end', 1);
  handlers['session/disposed']({ id: 'b' });
  assert.ok(active && !timer);
  send('a', 'turn/end', 2);
  assert.equal(active, false);
  await timer.fn();
  assert.equal(runs, 1);
  send('a', 'turn/start', 3);
  send('a', 'turn/end', 3);
  assert.ok(timer.delay > 50000);
  heap = 110;
  await timer.fn();
  assert.equal(runs, 1);
  send('b', 'turn/start', 2);
  cleanup();
  assert.ok(!timer && !active);
}

function delay() {
  let next = 0, active = false, denied = false, expiry, poll, timeout;
  const cancelled = [];
  const source = read('runtime/TurnDelay').replace(/^import .*$/gm, '').replace('export class', 'class');
  const Delay = vm.runInNewContext(stripTypeScriptTypes(source) + '\nTurnDelay', {
    hilog: logger, backgroundTaskManager: {
      requestSuspendDelay(reason, fn) {
        if (denied) throw new Error('quota');
        expiry = fn;
        return { requestId: ++next, actualDelayTime: next === 1 ? 8000 : 180000 };
      },
      cancelSuspendDelay(id) { cancelled.push(id); },
    },
    setInterval(fn) { poll = fn; return 1; }, clearInterval() { poll = null; },
    setTimeout(fn, ms) { timeout = { fn, ms }; return 2; }, clearTimeout() { timeout = null; },
  });
  const task = new Delay();
  const start = () => task.enter(() => active);
  start();
  assert.equal(next, 0);
  active = true;
  start(); start();
  assert.equal(next, 1);
  assert.equal(timeout.ms, 8000);
  const late = expiry;
  active = false;
  poll();
  assert.ok(!poll && !timeout);
  active = true;
  start(); late();
  assert.equal(timeout.ms, 45000);
  timeout.fn();
  start(); task.leave(); task.leave();
  start(); expiry();
  denied = true;
  start();
  assert.ok(!poll && !timeout);
  assert.deepEqual(cancelled, [1, 2, 3, 4]);
}

async function back() {
  const script = read('runtime/WebBack').split('`')[1];
  const events = [];
  const element = {
    getAttribute: () => 'settings', closest: () => null, getClientRects: () => [{}],
    contains: () => false, dispatchEvent(event) { events.push(event.key); },
  };
  let layers = [element], drawer = true, right = true;
  const document = {
    querySelectorAll: () => layers,
    querySelector: selector => selector.includes('data-sidebar-mask')
      ? drawer && { click() { events.push('drawer'); drawer = false; } }
      : right && { ...element, click() { events.push('right'); right = false; } },
  };
  const run = url => vm.runInNewContext(script, {
    document, location: { origin: url }, getComputedStyle: () => ({ visibility: 'visible' }),
    KeyboardEvent: class { constructor(type, init) { this.key = init.key; } },
  });
  assert.equal(run('https://example.invalid'), 'ignore');
  assert.equal(run(origin), 'layer');
  layers = [{ ...element, getAttribute: () => 'sidebar' }];
  assert.equal(run(origin), 'sidebar');
  assert.equal(run(origin), 'rightbar');
  assert.equal(run(origin), 'root');
  assert.deepEqual(events, ['Escape', 'drawer', 'right']);
  const index = read('pages/Index');
  let background = 0, respond;
  const page = { launchUrl: origin + '/', detachEngine() {}, backGeneration: 0,
    controller: { getUrl: () => origin + '/', runJavaScript: () => new Promise(resolve => { respond = resolve; }) },
    getUIContext: () => ({ getHostContext: () => ({ moveAbilityToBackground() { ++background; } }) }) };
  for (const method of ['filesAllowed', 'dismissWebLayer', 'onBackPress', 'onPageHide']) {
    const code = index.match(new RegExp('^  (?:private )?((?:async )?' + method + '\\([\\s\\S]*?^  })$', 'm'))[1];
    const js = stripTypeScriptTypes('class Page { ' + code + ' }');
    page[method] = vm.runInNewContext(js + '\nPage.prototype.' + method,
      { LOCAL_ORIGIN: origin, WEB_BACK: script, hilog: logger, setTimeout, clearTimeout });
  }
  page.forgeAccountOpen = true;
  assert.ok(page.onBackPress() && !page.forgeAccountOpen && !respond);
  page.safe = true;
  assert.equal(page.onBackPress(), false);
  page.safe = false;
  assert.ok(page.onBackPress());
  const first = respond;
  assert.ok(page.onBackPress());
  assert.equal(respond, first);
  page.onPageHide();
  first('root');
  await new Promise(setImmediate);
  assert.equal(background, 0);
  assert.ok(page.onBackPress());
  respond('root');
  await new Promise(setImmediate);
  assert.equal(background, 1);
}

(async () => {
  await activity();
  delay();
  await back();
})().catch(error => { console.error(error); process.exitCode = 1; });
