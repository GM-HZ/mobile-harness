'use strict';

// Pinned Alpine Node 24.14.1 uses an object argument for Process.spawn.
// libuv's socket pairs cannot cross exec on Mate 60. Use ordinary one-way
// pipes for stdio only. Never retry a spawn or touch IPC and extra channels.
const { closeSync } = require('node:fs');
const { errno } = require('node:os').constants;
let makePair;
function posixPipe() {
  const koffi = require('/dsh/node_modules/koffi');
  makePair ??= koffi.load(null).func('int pipe2(_Out_ int *fds, int flags)');
  const pair = [-1, -1];
  if (makePair(pair, 0x80000) !== 0) { // Linux O_CLOEXEC
    throw Object.assign(new Error('pipe2'), { errno: -koffi.errno() });
  }
  return pair;
}

function standard(stdio) {
  return Array.isArray(stdio) && stdio.length === 3 &&
    stdio.some(s => s.type === 'pipe') &&
    stdio.every(s => !s.ipc && ['pipe', 'fd', 'ignore'].includes(s.type));
}

function wrapSpawn(native, pipe = posixPipe) {
  return function spawn(options, ...rest) {
    if (rest.length || !standard(options?.stdio)) return native.apply(this, arguments);
    const close = [];
    const opened = [];
    let started = false;
    try {
      const stdio = options.stdio.map((s, index) => {
        if (s.type !== 'pipe') return s;
        const pair = pipe();
        const child = pair[index === 0 ? 0 : 1];
        const parent = pair[index === 0 ? 1 : 0];
        close.push(child, parent);
        const error = s.handle.open(parent);
        if (error) throw Object.assign(new Error('pipe open'), { errno: error });
        close.pop(); // libuv owns this descriptor now.
        opened.push(s.handle);
        return { type: 'fd', fd: child };
      });
      const code = native.call(this, { ...options, stdio });
      started = code === 0;
      return code;
    } catch (error) {
      if (Number.isInteger(error.errno) && error.errno < 0) return error.errno;
      throw error;
    } finally {
      for (const fd of close) closeSync(fd);
      if (!started) for (const handle of opened) handle.close();
    }
  };
}

// A synchronous caller cannot drain pipes on its own event loop. Run the
// same ChildProcess in a short-lived worker, with no shell or on-disk spool.
function runChild(options, done) {
  const { ChildProcess } = require('node:child_process');
  const child = new ChildProcess();
  const stdio = options.stdio.map(s => s.type === 'fd' ? s.fd : s.type);
  const output = [null, null, null];
  let timer, error, size = 0;
  function stop(reason) {
    if (error) return;
    error = reason;
    child.kill(options.killSignal || 'SIGTERM');
  }
  child.on('error', e => { error ??= e.errno || -errno.EIO; });
  child.on('close', (status, signal) => {
    clearTimeout(timer);
    done({ pid: child.pid || 0, status: status < 0 ? null : status, signal,
      error, output: child.pid ? output.map(parts => parts && Buffer.concat(parts)) : null });
  });
  const rc = child.spawn({ ...options, stdio });
  if (rc) {
    child.removeAllListeners('close');
    done({ pid: 0, status: null, signal: null, error: rc, output: null });
    return;
  }
  if (options.timeout > 0) timer = setTimeout(() => stop(-errno.ETIMEDOUT), options.timeout);
  for (const i of [1, 2]) {
    if (!child.stdio[i]) continue;
    output[i] = [];
    child.stdio[i].on('error', e => stop(e.errno || -errno.EIO));
    child.stdio[i].on('data', chunk => {
      if (error) return;
      output[i].push(chunk);
      size += chunk.length;
      if (options.maxBuffer > 0 && size > options.maxBuffer) stop(-errno.ENOBUFS);
    });
  }
  if (child.stdin) {
    child.stdin.on('error', e => { if (e.code !== 'EPIPE') stop(e.errno || -errno.EIO); });
    child.stdin.end(options.stdio[0].input);
  }
}

function spawnSync(options) {
  const { Worker, MessageChannel, receiveMessageOnPort } = require('node:worker_threads');
  const { port1, port2 } = new MessageChannel();
  const state = new Int32Array(new SharedArrayBuffer(4));
  const worker = new Worker(__filename, {
    execArgv: [], workerData: { options, port: port2, state }, transferList: [port2],
  });
  worker.on('error', () => {}); // See the bounded startup / heartbeat check below.
  try {
    let tick;
    while ((tick = Atomics.load(state, 0)) >= 0) {
      if (Atomics.wait(state, 0, tick, 30000) === 'timed-out' && Atomics.load(state, 0) === tick)
        return { error: -errno.EIO, status: null, signal: null, pid: 0, output: null };
    }
    const { message } = receiveMessageOnPort(port1);
    if (message.output) message.output = message.output.map(data => data && Buffer.from(data));
    return message;
  } finally {
    port1.close();
    worker.terminate();
  }
}

let installed = false;
function install() {
  if (installed) return;
  installed = true;
  const proto = process.binding('process_wrap').Process.prototype;
  const sync = process.binding('spawn_sync');
  const original = sync.spawn;
  proto.spawn = wrapSpawn(proto.spawn);
  sync.spawn = function(options) {
    if (!standard(options.stdio)) return original.apply(this, arguments);
    const { args, file, cwd, envPairs, uid, gid, detached, stdio, killSignal, timeout, maxBuffer } = options;
    return spawnSync({ args, file, cwd, envPairs, uid, gid, detached, stdio, killSignal, timeout, maxBuffer });
  };
}

if (require.main === module) {
  const { options, port, state } = require('node:worker_threads').workerData;
  const pulse = setInterval(() => Atomics.add(state, 0, 1), 2000);
  function finish(result) {
    clearInterval(pulse);
    port.postMessage(result);
    Atomics.store(state, 0, -1);
    Atomics.notify(state, 0);
  }
  try {
    if (process.platform === 'linux' && process.arch === 'arm64') install();
    runChild(options, finish);
  } catch (e) {
    finish({ error: e.errno || -errno.EIO, status: null, signal: null, pid: 0, output: null });
  }
}
module.exports = { install, wrapSpawn, spawnSync };
