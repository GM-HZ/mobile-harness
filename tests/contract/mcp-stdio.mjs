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
  transport.start = async () => { assert.equal(live, false); starts++; live = true; };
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
  if (mode === 'cancel') {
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
for (const mode of ['modern', 'legacy', 'exit', 'cancel']) await check(mode);
console.log('MCP stdio auto negotiation, fallback and cancellation OK');
