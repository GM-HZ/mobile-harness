// Drive the ArkTS polling loop at the times observed on a backgrounded Mate 60.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const engine = fs.readFileSync(process.argv[2], 'utf8');
const body = engine.match(/poc\.startNative\(root, mode === 'safe'\);([\s\S]*?setInterval\(checkNative, 50\);)/);
assert.ok(body);

function boot() {
  const state = { status: 2, now: 0, periods: [], writes: [], updates: [], snapshots: 0 };
  vm.runInNewContext(body[1].replace(' as BrowserSession', '').replace('(): void =>', '() =>'), {
    nativeStarted: 0, started: 0, root: 'root', launchFile: 'launch', mode: 'normal', context: {}, appGallery: false,
    Date: { now: () => state.now }, setInterval(fn, ms) { state.periods.push(ms); state.stopped = false; state.tick = fn; return 1; },
    stopPolling() { state.stopped = true; }, poc: { nativeStatus: () => state.status },
    hilog: { info() {}, warn() {}, error() {} },
    fileIo: { accessSync: () => !!state.session, readTextSync: () => JSON.stringify(state.session) },
    recovery: { write(mode, pending) { state.writes.push({ mode, pending }); } },
    savePluginSnapshot() { state.snapshots++; },
    publish(message, session, progress, failed = false) { state.updates.push({ session, failed }); },
  });
  assert.deepEqual(state.periods, [50]);
  return state;
}

const session = { url: 'http://127.0.0.1:19592/', cookie: 'fixture' };
for (const delay of [60100, 120100]) {
  const state = boot();
  state.now = delay;
  state.tick();
  state.tick();
  assert.ok(!state.stopped);
  assert.deepEqual(state.updates, [{ session: undefined, failed: delay > 120000 }]);
  assert.equal(state.writes.length, 0);
  state.now += 700;
  state.session = session;
  state.tick();
  state.tick();
  assert.equal(state.updates.length, 2);
  assert.equal(state.updates[1].session.url, session.url);
  assert.deepEqual(state.writes, [{ mode: 'normal', pending: false }]);
  assert.equal(state.snapshots, 1);
  assert.deepEqual(state.periods, [50, 200, 1000]);
}
for (const failure of [{ status: -2, session }, { session: { ...session, url: 'https://example.invalid' } },
                       { session: { url: session.url } }]) {
  const state = Object.assign(boot(), failure);
  state.tick();
  assert.ok(state.stopped && state.updates[0].failed);
  assert.equal(state.snapshots, 0);
  assert.equal(state.writes.length, 0);
}

// A late descriptor still needs a quick handoff. Once ready, only check for Host failure.
for (const delay of [2000, 14000]) {
  const state = boot();
  state.now = delay;
  if (delay > 8000) state.tick();
  state.session = session;
  state.tick();
  state.tick();
  assert.deepEqual(state.periods, delay > 8000 ? [50, 200, 1000] : [50, 1000]);
  assert.equal(state.snapshots, 1);
  state.status = -1;
  state.tick();
  assert.ok(state.stopped && state.updates.at(-1).failed);
}
