const installed = require('/fetch-shim.cjs').installFetchShim();
if (!process.env.HARMONY_PROOT_MANAGED_SHELL) console.log('PHONE_FETCH_SHIM', installed);

if (process.env.HARMONY_PROOT_MANAGED_SHELL === '1') {
  if (process.platform === 'linux' && process.arch === 'arm64' &&
      process.versions.node === '24.14.1' && !process.permission) {
    require('/guest-stdio.cjs').install();
  }
  const original = process.memoryUsage;
  function memoryUsage() {
    try {
      return original.apply(this, arguments);
    } catch (error) {
      if (error?.syscall !== 'uv_resident_set_memory' ||
          !['ENOENT', 'EACCES', 'EPERM'].includes(error.code)) throw error;
      // Node collects these independent counters only after reading RSS.
      // Never report peak usage as the resident set or invent allocator totals.
      const heap = require('node:v8').getHeapStatistics();
      return {
        rss: null,
        heapTotal: heap.total_heap_size,
        heapUsed: heap.used_heap_size,
        external: heap.external_memory,
        arrayBuffers: null,
      };
    }
  }
  Object.defineProperty(memoryUsage, 'rss', Object.getOwnPropertyDescriptor(original, 'rss'));
  process.memoryUsage = memoryUsage;
}
