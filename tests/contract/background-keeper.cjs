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
    ContinuousTaskCancelReason: { USER_CANCEL: 1, SYSTEM_CANCEL: 2, USER_CANCEL_REMOVE_NOTIFICATION: 3 },
    ContinuousTaskDetailedCancelReason: { USER_CANCEL_REMOVE_NOTIFICATION: 3 },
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
    cancel(reason = 2, detailedReason) { for (const cb of [...listeners.get('continuousTaskCancel')]) cb({ reason, detailedReason }); },
    suspend() { for (const cb of [...listeners.get('continuousTaskSuspend')]) cb({ suspendReason: 1 }); },
    resume() { for (const cb of [...listeners.get('continuousTaskActive')]) cb({}); },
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
function engine(keeper, prefs) {
  const other = require('node:path').join(require('node:path').dirname(process.argv[2]), 'DshEngine.ets');
  const text = readFileSync(other, 'utf8').replace(/^import .*;$/gm, '').replace(/^export /gm, '');
  const fs = { OpenMode: {}, readTextSync: () => prefs.saved, openSync: () => ({fd: 2}),
    writeSync: (fd, body) => { prefs.saved = body; }, closeSync() {}, accessSync: () => prefs.busy };
  const app = vm.runInNewContext(stripTypeScriptTypes(text) + '\ndshEngine', {
    fileIo: fs, hilog: { info() {}, warn() {} }, isAppGalleryBuild: () => !!prefs.gallery, backgroundKeeper: keeper,
  });
  app.start = () => {};
  app.attach(ctx, () => {});
  app.session = {safe:false};
  return app;
}

async function test() {
  {
    const r = runtime(), prefs = { saved: '{"enabled":true}', busy: true };
    const app = engine(r.keeper, prefs);
    assert.equal(app.isBackgroundEnabled(), true, 'restore explicit opt-in');
    assert.equal(app.needsTurnDelay(ctx), true, 'permission not yet granted');
    r.platform.startBackgroundRunning = async () => { throw Error('quota'); };
    await app.setBackgroundEnabled(ctx, true);
    assert.equal(app.needsTurnDelay(ctx), true, 'denied grant must not suppress short task');
    prefs.busy = false;
    assert.equal(app.needsTurnDelay(ctx), false);
    prefs.busy = true;
    app.session.safe = true;
    assert.equal(app.needsTurnDelay(ctx), false);
    app.session.safe = false;
    prefs.gallery = true;
    assert.equal(app.needsTurnDelay(ctx), false);
    assert.equal(engine(runtime().keeper, prefs).isBackgroundEnabled(), false);
    assert.equal(engine(runtime().keeper, {saved:'{"enabled":true'}).isBackgroundEnabled(), false);
  }
  for (const [reason, detail] of [[1], [3], [2,3], [2,12], [2,14]]) {
    const r = runtime(), prefs = { saved:'{"enabled":false}', busy:true };
    const app = engine(r.keeper, prefs);
    await app.setBackgroundEnabled(ctx, true);
    assert.equal(app.needsTurnDelay(ctx), false);
    r.suspend();
    assert.equal(app.needsTurnDelay(ctx), true);
    r.resume();
    assert.equal(app.needsTurnDelay(ctx), false);
    r.cancel(reason,detail);
    assert.equal(app.needsTurnDelay(ctx), true);
    await tick();
    const enabled = detail === 12 || detail === 14;
    assert.equal(app.isBackgroundEnabled(),enabled);
    assert.equal(JSON.parse(prefs.saved).enabled,enabled);
    r.check(false);
  }
  {
    const r = runtime();
    await r.keeper.start(ctx);
    r.check(true);
    r.cancel();
    await tick();
    await r.retry();
    r.check(true);
    r.cancel();
    await tick();
    r.check(false);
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
