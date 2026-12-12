// Run the actual ArkTS lifecycle with controllable platform promises and timers.
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { stripTypeScriptTypes } = require('node:module');
const vm = require('node:vm');
const source = readFileSync(process.argv[2], 'utf8').replace(/^import .*;$/gm, '').replace(/^export /gm, '');
const code = stripTypeScriptTypes(source) + '\nbackgroundKeeper';
const tick = () => new Promise(resolve => setImmediate(resolve));
const ctx = { abilityInfo: {}, filesDir: 'fixture' };
function runtime() {
  const timers = new Map();
  const listeners = new Map();
  const counts = { starts: 0, stops: 0, locks: 0, notices: 0 };
  let id = 0;
  const schedule = (fn, ms) => { timers.set(++id, {fn, ms}); return id; };
  const clear = key => timers.delete(key);
  const platform = {
    BackgroundMode: { DATA_TRANSFER: 1 },
    async startBackgroundRunning() { counts.starts++; },
    async stopBackgroundRunning() { counts.stops++; },
    on(type, handler) {
      if (!listeners.has(type)) listeners.set(type, new Set());
      listeners.get(type).add(handler);
    },
    off(type, handler) { listeners.get(type).delete(handler); },
  };
  const keeper = vm.runInNewContext(code, {
    setInterval: schedule, setTimeout: schedule, clearInterval: clear, clearTimeout: clear,
    hilog: { info() {}, warn() {} }, backgroundTaskManager: platform,
    wantAgent: { OperationType: {}, async getWantAgent() { return {}; } },
    runningLock: { RunningLockType: {}, isSupported() { return true; },
      async create() { return { hold() { counts.locks++; }, unhold() { counts.locks--; } }; } },
    notificationManager: {
      SlotType: {}, ContentType: {}, isNotificationEnabledSync: () => true,
      async publish() { counts.notices++; }, async cancel() { counts.notices = 0; },
    },
    util: { TextEncoder }, fileIo: { OpenMode: {}, openSync: () => ({}), writeSync() {}, closeSync() {} },
  });
  return { keeper, counts, platform, timers,
    cancel() { for (const cb of [...listeners.get('continuousTaskCancel')]) cb({}); },
    async retry() {
      const timer = [...timers].find(([, value]) => value.ms === 3000);
      assert.ok(timer);
      timers.delete(timer[0]);
      timer[1].fn();
      await tick();
    },
    check(active) {
      assert.deepEqual([...timers.values()].map(t => t.ms).sort((a, b) => a - b), active ? [5000, 60000] : []);
      for (const set of listeners.values()) assert.equal(set.size, Number(active));
      assert.equal(counts.locks, Number(active));
      assert.equal(counts.notices, Number(active));
    },
  };
}
async function test() {
  {
    const r = runtime();
    await r.keeper.start(ctx);
    r.check(true);
    r.cancel();
    await tick();
    await r.retry();
    r.check(true);
    await r.keeper.stop(ctx);
    r.check(false);
  }
  {
    const r = runtime();
    await Promise.all([r.keeper.start(ctx), r.keeper.start(ctx)]);
    assert.equal(r.counts.starts, 1);
    r.cancel();
    await r.keeper.stop(ctx);
    r.check(false);
  }
  {
    const r = runtime();
    const pending = Promise.withResolvers();
    r.platform.startBackgroundRunning = () => pending.promise;
    const start = r.keeper.start(ctx);
    await tick();
    const stop = r.keeper.stop(ctx);
    pending.resolve();
    await Promise.all([start, stop]);
    r.check(false);
    assert.equal(r.counts.stops, 1);
  }
}
test().catch(error => { console.error(error); process.exitCode = 1; });
