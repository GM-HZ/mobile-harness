'use strict';
const assert = require('node:assert/strict');
const { openSync, closeSync, fstatSync } = require('node:fs');
const { wrapSpawn, install } = require('../../runtime/harmonyos/compat/guest-stdio.cjs');
const cp = require('node:child_process');

function streams() {
  return Array.from({ length: 3 }, () => ({
    type: 'pipe',
    handle: {
      open(fd) { this.fd = fd; return 0; },
      close() { closeSync(this.fd); },
    },
  }));
}
function closed(fd) {
  assert.throws(() => fstatSync(fd), { code: 'EBADF' });
}
for (const rc of [0, -13]) {
  const options = { stdio: streams() };
  const pairs = [];
  const spawn = wrapSpawn(({ stdio }) => {
    assert.deepEqual(stdio.map(s => s.fd), [pairs[0][0], pairs[1][1], pairs[2][1]]);
    assert.deepEqual(options.stdio.map(s => s.handle.fd), [pairs[0][1], pairs[1][0], pairs[2][0]]);
    return rc;
  }, () => {
    pairs.push([openSync('/dev/null', 'r'), openSync('/dev/null', 'w')]);
    return pairs.at(-1);
  });
  assert.equal(spawn(options), rc);
  if (!rc) options.stdio.forEach(s => s.handle.close());
  pairs.flat().forEach(closed);
}
let first;
const partial = wrapSpawn(() => assert.fail('spawn after pipe failure'), () => {
  if (first) throw Object.assign(new Error(), { errno: -24 });
  return first = [openSync('/dev/null', 'r'), openSync('/dev/null', 'w')];
});
assert.equal(partial({ stdio: streams() }), -24);
first.forEach(closed);
const passthrough = wrapSpawn(x => x, () => assert.fail('unexpected pipe'));
for (const stdio of [[...streams(), { ipc: true }], [{ type: 'ignore' }], Array(3).fill({ type: 'fd', fd: 2 })]) {
  const options = { stdio };
  assert.equal(passthrough(options), options);
}
install();
install();
const result = cp.spawnSync('/bin/sh', ['-c', 'cat; printf ERR >&2; exit 37'], {
  input: Buffer.alloc(160000, 42), timeout: 5000,
});
assert.equal(result.status, 37);
assert.deepEqual(result.stdout, Buffer.alloc(160000, 42));
assert.equal(result.stderr.toString(), 'ERR');
assert.equal(cp.execFileSync('/bin/sh', ['-c', 'printf A'], { encoding: 'utf8' }), 'A');
assert.equal(cp.spawnSync('/missing-mh-command').error.code, 'ENOENT');
assert.equal(cp.spawnSync('/bin/sh', ['-c', 'exec sleep 2'], { timeout: 40 }).error.code, 'ETIMEDOUT');
assert.equal(cp.spawnSync('/bin/sh', ['-c', 'echo twelve'], { maxBuffer: 1 }).error.code, 'ENOBUFS');
console.log('Verified managed guest pipe ownership, input, output, status, errors and limits');
