'use strict';

const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { resolve } = require('node:path');
const { runInNewContext } = require('node:vm');

const filename = resolve(__dirname, '../../runtime/harmonyos/compat/fetch-shim-boot.cjs');
const source = readFileSync(filename, 'utf8');
const residentError = code => Object.assign(new Error('Resident memory unavailable'), {
  syscall: 'uv_resident_set_memory',
  code,
});

function boot(managed, original) {
  const rssError = residentError('EACCES');
  original.rss = () => { throw rssError; };
  const process = { env: { HARMONY_PROOT_MANAGED_SHELL: managed }, memoryUsage: original };
  let heapCalls = 0;
  let fetchInstalls = 0;
  runInNewContext(source, {
    process,
    console: { log() {} },
    require(name) {
      if (name === '/fetch-shim.cjs') {
        return { installFetchShim() { fetchInstalls++; return true; } };
      }
      assert.equal(name, 'node:v8');
      return {
        getHeapStatistics() {
          heapCalls++;
          return { total_heap_size: 40, used_heap_size: 20, external_memory: 3, peak_malloced_memory: 500 };
        },
      };
    },
  }, { filename });
  assert.equal(fetchInstalls, 1);
  assert.equal(process.memoryUsage.rss, original.rss);
  assert.throws(() => process.memoryUsage.rss(), error => error === rssError);
  return { process, heapCalls: () => heapCalls };
}

const native = { rss: 100, heapTotal: 40, heapUsed: 20, external: 3, arrayBuffers: 2 };
const normal = boot('1', function original(argument) {
  assert.equal(this.tag, 'caller');
  assert.equal(argument, 'original argument');
  return native;
});
assert.equal(normal.process.memoryUsage.call({ tag: 'caller' }, 'original argument'), native);
assert.equal(normal.heapCalls(), 0);

for (const code of ['ENOENT', 'EACCES', 'EPERM']) {
  const error = residentError(code);
  const guest = boot('1', () => { throw error; });
  assert.equal(guest.heapCalls(), 0);
  assert.deepEqual({ ...guest.process.memoryUsage() }, {
    rss: null, heapTotal: 40, heapUsed: 20, external: 3, arrayBuffers: null,
  });
  assert.equal(guest.heapCalls(), 1);
}

for (const error of [
  residentError('EINVAL'),
  Object.assign(new Error('Other operation failed'), { code: 'ENOENT', syscall: 'open' }),
  new TypeError('unexpected'),
  null,
]) {
  const guest = boot('1', () => { throw error; });
  assert.throws(() => guest.process.memoryUsage(), actual => actual === error);
  assert.equal(guest.heapCalls(), 0);
}

for (const flag of [undefined, '0']) {
  const error = residentError('EPERM');
  const original = () => { throw error; };
  const outside = boot(flag, original);
  assert.equal(outside.process.memoryUsage, original);
  assert.throws(() => outside.process.memoryUsage(), actual => actual === error);
  assert.equal(outside.heapCalls(), 0);
}
console.log('Verified managed guest memory usage and native RSS behavior');
