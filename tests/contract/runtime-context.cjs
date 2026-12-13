'use strict';

const assert = require('node:assert/strict');
require('./workspace-policy.cjs');
require('./workspace-migrate.cjs');
const workspace = require('node:fs').realpathSync(__dirname);
globalThis.__harmonyWorkspace = require('../../packages/dsh-host/dsh-harmony-workspace.cjs').createWorkspacePolicy(workspace);
const plugin = require('../../packages/dsh-host/dsh-harmony-environment.cjs');
delete globalThis.__harmonyWorkspace;


const agent = { session: { id: 'fake-session-id' } };
let cwd = workspace;
let host;
const entries = [];


assert.deepEqual(plugin.inject, ['systemPrompt', 'workingDirectory']);
plugin.apply({
  systemPrompt: {
    getContextOrder(name) {
      assert.equal(name, 'WORKING_DIRECTORY');
      return 100;
    },
    context(entry) {
      entries.push(entry);
    },
  },
  workingDirectory: {
    host(session) {
      assert.equal(session, agent.session);
      return host;
    },
    get(session) {
      assert.equal(session, agent.session);
      assert.equal(host, undefined, 'Remote context must not inspect the local directory');
      return cwd;
    },
  },
});

assert.equal(entries.length, 1);
const [entry] = entries;
assert.equal(entry.name, 'harmony:environment');
assert.equal(entry.order, 101);
assert.equal(entry.interpolate, false);
assert.equal(entry.text({}), '');
assert.equal(entry.text({ session: agent.session }), '');
assert.equal(entry.text({ agent: {} }), '');

for (cwd of [workspace, workspace + '/fake-project-name']) {
  const text = entry.text({ agent });
  assert.match(text, /位于受管工作区范围内/);
  assert.match(text, /DSH Host 与 Alpine 工作区环境分开/);
  assert.match(text, /清单仅表示安装.*未经实测的能力视为未知/);
  assert.match(text, /授权范围内做小范围实测.*审批限制.*安装须有授权/);
  assert.ok(text.length <= 270);
  assert.doesNotMatch(text, /fake-|workspace-native|\//);
}
for (cwd of [workspace + '-old/fake-project-name', workspace + '/../fake-home-dir']) {
  const text = entry.text({ agent });
  assert.match(text, /在受管工作区之外.*旧项目/);
  assert.ok(text.length <= 270);
  assert.doesNotMatch(text, /fake-|workspace-native|\//);
}
cwd = undefined;
assert.match(entry.text({ agent }), /目录归属未知/);
cwd = 'fake-relative-dir';
assert.match(entry.text({ agent }), /目录归属未知/);
host = { id: 'fake-remote-host', cwd: '/fake-remote-path' };
assert.equal(entry.text({ agent }), '');
host = undefined;
cwd = workspace;
assert.match(entry.text({ agent }), /位于受管工作区范围内/);
assert.equal(entries.length, 1);
console.log('Verified the local Harmony runtime context and session scope');

// Apply the actual boot adapter to the assembled tool without starting DSH.
if (process.argv.includes('--assembled')) {
  const fs = require('node:fs');
  const source = fs.readFileSync(0, 'utf8');
  assert.ok(source.length > 0);
  const boot = fs.readFileSync(require.resolve('../../packages/dsh-host/dsh-native-web.cjs'), 'utf8');
  const body = name => {
    const start = boot.indexOf('function ' + name + '(');
    assert.ok(start >= 0);
    return boot.slice(start, boot.indexOf('\n}', start) + 2);
  };
  const patch = require('node:vm').runInNewContext(
    body('replacePinned') + '\n' + body('patchWorkspaceDependencies') + '\npatchWorkspaceDependencies',
    { root: '/example' },
  );
  const output = patch(source);
  assert.match(output, /inventory only/);
  assert.ok(!output.includes('Use these libraries for Office files'));
  assert.match(output, /dsh-harmony-workspace-deps.json/);
  assert.throws(() => patch(output), /Unexpected pinned/);
  const check = require('node:child_process').spawnSync(process.execPath, ['--input-type=module', '--check'], { input: output });
  assert.equal(check.status, 0, check.stderr.toString().slice(0, 200));
}
