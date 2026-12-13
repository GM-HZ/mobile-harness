'use strict';

const assert = require('node:assert/strict');
const { mkdtempSync, mkdirSync, realpathSync, existsSync, linkSync, symlinkSync, unlinkSync,
  readFileSync, writeFileSync, rmSync, rmdirSync, truncateSync } = require('node:fs');
const { tmpdir } = require('node:os');
const { join } = require('node:path');
const { createWorkspacePolicy } = require('../../packages/dsh-host/dsh-harmony-workspace.cjs');

async function verify(fixture) {
  const root = join(fixture, 'workspace-native');
  const legacy = join(fixture, 'native-benchmark-home');
  const source = join(legacy, 'project');
  const target = join(root, 'project-' + require('node:crypto').createHash('sha256').update('current').digest('hex').slice(0, 12));
  mkdirSync(source, { recursive: true });
  mkdirSync(root);
  const file = join(source, 'document');
  writeFileSync(file, 'old project');
  const session = { id: 'current', header: { cwd: source } };
  const other = { id: 'other', header: { cwd: source } };
  const agent = { session };
  const cwds = new Map([[session, source], [other, source]]);
  const project = { path: source, sessionIds: [session.id] };
  let access;
  let remote;
  let definition;
  globalThis.__harmonyWorkspace = createWorkspacePolicy(root);
  const plugin = require('../../packages/dsh-host/dsh-harmony-migrate.cjs');
  delete globalThis.__harmonyWorkspace;
  let checkpoints = 0;
  const principal = { kind: 'owner' };
  plugin.apply({
    invocation: { peer: { principal } },
    sessions: { flush(value) { assert.equal(value, session); checkpoints++; return true; } },
    on(name, handler) { assert.equal(name, 'working-directory/access'); access = handler; },
    commands: { register(command) { definition = command; } },
    workspaceRegistry: { list: () => [project] },
    workingDirectory: {
      get: value => cwds.get(value),
      host: () => remote,
      async set(value, path) {
        if (path === source) assert.equal(plugin.allowsRollback(value, path), true);
        await access({ agent: value, path, signal: new AbortController().signal }, () => cwds.set(value.session, path));
        return path;
      },
    },
  });
  const invoke = (rawInput, value = agent, signal = new AbortController().signal) =>
    definition.handler({ rawInput, agent: value, signal });
  async function preview() {
    const result = await invoke('preview');
    assert.equal(result.kind, 'success', result.text);
    return result.text.match(/([0-9a-f]{12})。$/u)[1];
  }

  assert.equal(definition.name, 'workspace-migrate');
  assert.equal(definition.recordInput, false);
  const check = path => access({ agent, path, signal: new AbortController().signal }, () => true);
  assert.equal(check(null), true);
  assert.equal(check(root), true);
  assert.throws(() => check(source));
  principal.kind = 'guest';
  assert.equal((await invoke('preview')).kind, 'error');
  principal.kind = 'owner';
  agent.status = 'running';
  assert.equal((await invoke('preview')).kind, 'error');
  agent.status = 'idle';
  remote = { id: 'remote' };
  assert.equal((await invoke('preview')).kind, 'error');
  remote = undefined;
  assert.equal((await invoke('preview', { session: other })).kind, 'error');
  const hidden = join(source, '.ssh');
  writeFileSync(hidden, 'secret');
  assert.equal((await invoke('preview')).kind, 'error');
  unlinkSync(hidden);
  mkdirSync(join(source, '.dsh'));
  writeFileSync(join(source, '.dsh', 'project'), 'local');
  for (const createLink of [symlinkSync, linkSync]) {
    const alias = join(source, 'alias');
    createLink(file, alias);
    assert.equal((await invoke('preview')).kind, 'error');
    unlinkSync(alias);
  }
  const large = join(source, 'large');
  writeFileSync(large, '');
  truncateSync(large, 32 * 1024 * 1024 + 1);
  assert.equal((await invoke('preview')).kind, 'error');
  unlinkSync(large);
  let code = await preview();
  const originalNow = Date.now;
  try {
    const expired = Date.now() + 121_000;
    Date.now = () => expired;
    assert.equal((await invoke('confirm ' + code)).kind, 'error');
  } finally {
    Date.now = originalNow;
  }
  code = await preview();
  assert.equal(existsSync(target), false);
  assert.equal((await invoke('confirm ' + code, { session: other })).kind, 'error');
  writeFileSync(file, 'changed');
  assert.equal((await invoke('confirm ' + code)).kind, 'error');
  assert.equal(existsSync(target), false);
  code = await preview();
  mkdirSync(target);
  assert.equal((await invoke('confirm ' + code)).kind, 'error');
  assert.equal(cwds.get(session), source);
  rmdirSync(target);
  code = await preview();
  assert.equal((await invoke('confirm ' + code)).kind, 'success');
  assert.equal(cwds.get(session), target);
  assert.equal(checkpoints, 1);
  assert.equal(readFileSync(join(target, '.dsh', 'project'), 'utf8'), 'local');
  assert.equal(readFileSync(join(target, 'document'), 'utf8'), 'changed');
  assert.equal(readFileSync(file, 'utf8'), 'changed');
  assert.equal((await invoke('confirm ' + code)).kind, 'error');
  assert.equal((await invoke('rollback', { session: other })).kind, 'error');
  assert.equal(plugin.allowsRollback(agent, source), false);
  assert.equal((await invoke('rollback')).kind, 'success');
  assert.equal(checkpoints, 2);
  assert.equal(cwds.get(session), source);
  assert.equal(plugin.allowsRollback(agent, source), false);
  assert.equal(existsSync(join(target, 'document')), true);
  assert.equal((await invoke('rollback')).kind, 'error');
}

const fixture = realpathSync(mkdtempSync(join(tmpdir(), 'mh-workspace-migrate-')));
verify(fixture).then(() => console.log('Verified bounded owner-only workspace migration and rollback'))
  .finally(() => rmSync(fixture, { recursive: true, force: true }))
  .catch(error => { console.error(error); process.exitCode = 1; });
