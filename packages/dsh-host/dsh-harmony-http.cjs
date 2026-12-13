'use strict';
const { createHash } = require('node:crypto');

// Keep Undici's dispatcher, proxy policy, framing callbacks and errors intact.
// Only the locked llhttp instantiation changes when native WASM is unavailable.
function patchClientH1(source) {
  const expected = '97cf58240522f61719e6a94f6b5276c0c50fe285d6d50487d7d5fd090fd2d67e';
  if (createHash('sha256').update(source).digest('hex') !== expected) {
    throw new Error('Unexpected locked Undici HTTP/1 parser integration');
  }
  // The 8.12 dispatcher checks for WASM before loading llhttp. Replace the
  // whole initializer, including its availability check, only in jitless mode.
  const start = source.indexOf("  if (typeof WebAssembly === 'undefined') {");
  const end = source.indexOf('    env: {', start);
  if (start < 0 || end < 0 || !source.slice(start, end).includes('return new WebAssembly.Instance(mod, {')) {
    throw new Error('Unexpected Undici llhttp initialization');
  }
  return source.slice(0, start) + '  return globalThis.__harmonyLlhttp({\n' + source.slice(end);
}

// Materializing the Node web constructors in the shim also creates a shared
// dispatcher. Let packaged Undici install its default after the parser hook
// is active. Its initializer preserves existing dispatchers and proxy policy.
function installHostFetch(modules, shim) {
  if (typeof WebAssembly === 'undefined') require(require('node:path').join(modules, 'undici/lib/global.js'));
  return shim.installFetchShim();
}

module.exports = { patchClientH1, installHostFetch };
