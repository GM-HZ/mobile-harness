'use strict';

// Loaded by the embedded Host before any plugins. Neither the UI nor guest
// commands need a GC hook. The native flag is absent in restricted profiles.
const fs = require('node:fs');
const path = require('node:path');
const marker = path.join(__dirname, 'tmp', 'mh-active-turn');
const collect = globalThis.__mhCollectIdle;
if (collect) globalThis.__mhCollectIdle = undefined;

function publish(active) {
  try {
    if (active) fs.writeFileSync(marker, '', { flag: 'wx', mode: 0o600 });
    else fs.unlinkSync(marker);
  } catch (error) {
    if (error.code !== (active ? 'EEXIST' : 'ENOENT')) console.warn('Host activity signal unavailable');
  }
}

exports.apply = function apply(ctx) {
  const turns = new Map();
  let timer, lastRun = -Infinity, retained = 0;
  const growth = 64 * 1024 * 1024;
  function schedule() {
    if (!collect || timer || turns.size) return;
    timer = setTimeout(async () => {
      timer = undefined;
      if (turns.size || process.memoryUsage().heapUsed < retained + growth) return;
      lastRun = performance.now();
      try {
        await collect({ type: 'major', execution: 'async' });
        retained = process.memoryUsage().heapUsed;
      } catch {
        // Collection is optional. Leave normal V8 heuristics in control.
      }
    }, Math.max(6000, lastRun + 60000 - performance.now()));
    timer.unref();
  }

  function finish(session) {
    if (turns.delete(session.id) && !turns.size) {
      publish(false);
      schedule();
    }
  }
  publish(false);
  schedule();
  ctx.on('session/event', (session, event) => {
    if (event.type === 'turn/start') {
      clearTimeout(timer);
      timer = undefined;
      if (!turns.size) publish(true);
      turns.set(session.id, event.data.turn);
    } else if (event.type === 'turn/end' && turns.get(session.id) === event.data.turn) {
      finish(session);
    }
  });
  ctx.on('session/disposed', finish);
  ctx.effect(() => () => {
    clearTimeout(timer);
    turns.clear();
    publish(false);
  }, 'HarmonyOS Host activity');
};
