// Only DSH's Office Kit consumer resolves this adapter. The engine remains the pinned upstream package.
import { ConversionError, discoverRuntime as discoverKit } from '@deepseek-ai/libreoffice-kit';
export { ConversionError };

// Discovery must never fetch assets. Resolve relative to the actual Kit, not this adapter.
export function discoverRuntime() {
  return discoverKit();
}

export function createConverter(options) {
  return globalThis.__harmonyOffice.createConverter(options);
}
