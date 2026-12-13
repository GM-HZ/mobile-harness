'use strict';

// A preloaded module is already cached by the time Node starts its Worker.
// Keep this entry separate so the request is always consumed exactly once.
const { errno } = require('node:os').constants;
const { install, runChild } = require('./guest-stdio.cjs');
const { options, port, state } = require('node:worker_threads').workerData;
const pulse = setInterval(() => Atomics.add(state, 0, 1), 2000);
function finish(result) {
  clearInterval(pulse);
  port.postMessage(result);
  Atomics.store(state, 0, -1);
  Atomics.notify(state, 0);
}
try {
  if (process.env.HARMONY_PROOT_MANAGED_SHELL === '1' && process.platform === 'linux' &&
      process.arch === 'arm64' && process.versions.node === '24.14.1' && !process.permission) install();
  runChild(options, finish);
} catch (e) {
  finish({ error: e.errno || -errno.EIO, status: null, signal: null, pid: 0, output: null });
}
