// Exercise the pinned SDK's actual auto-negotiation with an in-memory pipe.
// The base transport prototype matters: a subclass already negotiates in place.
import assert from 'node:assert/strict';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
const sdk = pathToFileURL(resolve(process.argv[2], 'node_modules/@modelcontextprotocol/client/dist') + '/');
const { Client } = await import(new URL('index.mjs', sdk));
const { StdioClientTransport } = await import(new URL('stdio.mjs', sdk));
globalThis.__harmonyMcpSpawn = () => assert.fail('unexpected subprocess');

async function check(mode) {
  const transport = new StdioClientTransport({ command: 'unused' });
  const client = new Client({ name: 'contract', version: '1' }, { versionNegotiation: { mode: 'auto' } });
  const methods = [];
  let starts = 0, closes = 0, disposed = 0, live = false;
  const end = () => {
    if (live) {
      live = false;
      transport.onclose();
    }
  };
  transport.onclose = () => { closes++; };
  transport.start = async () => {
    assert.equal(live, false);
    starts++;
    if (mode === 'missing') throw new Error('local package missing');
    live = true;
  };
  transport.close = async () => end();
  transport._dispose = async () => { assert.equal(live, false); disposed++; };
  transport.send = async ({ method, params, id }) => {
    assert.ok(live);
    methods.push(method);
    const reply = body => transport.onmessage({ jsonrpc: '2.0', id, ...body });
    if (method === 'server/discover') {
      if (mode === 'cancel') return transport.close();
      if (mode === 'exit') return end();
      if (mode === 'modern') return reply({ result: {
        supportedVersions: ['2026-07-28'], capabilities: { tools: {} }, ttlMs: 0, cacheScope: 'private',
      } });
      return reply({ error: { code: -32601, message: 'Method not found' } });
    }
    if (method === 'initialize') return reply({ result: {
      protocolVersion: params.protocolVersion, capabilities: { tools: {} }, serverInfo: { name: mode, version: '1' },
    } });
    if (method === 'tools/list') return reply({ result: mode === 'modern' ? { resultType: 'complete', ttlMs: 0, cacheScope: 'private', tools: [] } : { tools: [] } });
    assert.equal(method, 'notifications/initialized');
  };
  const connect = client.connect(transport, { timeout: 1000 });
  if (mode === 'missing') {
    await assert.rejects(connect, /local package missing/);
    assert.deepEqual(methods, []);
  } else if (mode === 'cancel') {
    await assert.rejects(connect, /closed during the server\/discover probe/);
    assert.deepEqual(methods, ['server/discover']);
  } else {
    await connect;
    assert.deepEqual((await client.request({ method: 'tools/list' })).tools, []);
    assert.deepEqual(methods, mode === 'modern' ? ['server/discover', 'tools/list']
      : ['server/discover', 'initialize', 'notifications/initialized', 'tools/list']);
    await client.close();
  }
  assert.equal(closes, 1);
  assert.equal(live, false);
  assert.equal(starts, mode === 'exit' ? 2 : 1);
  assert.equal(disposed, mode === 'exit' ? 1 : 0);
}
for (const mode of ['modern', 'legacy', 'exit', 'cancel', 'missing']) await check(mode);
console.log('MCP stdio auto negotiation, fallback and cancellation OK');

// Run the assembled deadline calculation against a controlled clock.
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
const source = readFileSync(resolve(process.argv[2], 'node_modules/@deepseek-ai/dsh-mcp-client/lib/index.js'), 'utf8');
const defaults = source.indexOf('const DEFAULT_PROBE_TIMEOUT_MS');
const probe = source.indexOf('async function probeServer(', defaults);
const start = source.indexOf('const spec = resolveProbeOptions(options);', probe);
const binding = source.indexOf('const binding =', start);
const list = source.indexOf('stage = "list";', binding);
const tools = source.indexOf('const toolNames =', list);
assert.ok(defaults >= 0 && defaults < probe && probe < start && start < binding && binding < list && list < tools);
function deadlines(transport, startupTimeoutMs, elapsed, timeoutMs) {
  const clock = { now: 100 };
  return [...runInNewContext(`
    ${source.slice(defaults, probe)}
    ${source.slice(start, binding)}
    const initial = remaining();
    clock.now += elapsed;
    let stage;
    ${source.slice(list, tools)}
    [initial, remaining()]
  `, { config: { transport, startupTimeoutMs }, options: { timeoutMs }, elapsed,
    Date: { now: () => clock.now }, clock, __harmonyMcpSpawn: globalThis.__harmonyMcpSpawn })];
}
assert.deepEqual(deadlines('stdio', 60000, 12000), [30000, 10000]);
assert.deepEqual(deadlines('stdio', 15000, 12000), [15000, 3000]);
assert.deepEqual(deadlines('stdio', 2000, 1900), [2000, 100]);
assert.deepEqual(deadlines('stdio', undefined, 9000), [10000, 1000]);
assert.deepEqual(deadlines('stdio', 30000, 3000, 7000), [7000, 4000]);
assert.deepEqual(deadlines('stdio', 30000, 1000, 20000), [20000, 19000]);
assert.deepEqual(deadlines('streamable-http', 30000, 4000), [10000, 6000]);
delete globalThis.__harmonyMcpSpawn;
assert.deepEqual(deadlines('stdio', 30000, 4000), [10000, 6000]);
console.log('MCP probe deadlines OK');
