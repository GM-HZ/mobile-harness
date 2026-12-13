'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { createWorkspacePolicy } = require('../../packages/dsh-host/dsh-harmony-workspace.cjs');

const tmp = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'mh-workspace-')));
try {
  const root = path.join(tmp, 'workspace-native');
  const home = path.join(tmp, 'native-benchmark-home');
  fs.mkdirSync(home);
  fs.mkdirSync(root);
  const policy = createWorkspacePolicy(root);
  const child = path.join(root, '中文 项目');
  const legacy = path.join(home, 'dev');
  for (const dir of [legacy, child, root + '-old']) fs.mkdirSync(dir);
  fs.symlinkSync(legacy, path.join(child, 'outside'));
  const file = path.join(child, 'source.js');
  fs.writeFileSync(file, '42');
  for (const invalid of [home, legacy, root + '-old', path.join(child, 'outside'), '../', '', '/workspace-native', file]) {
    assert.throws(() => policy.requireDirectory(invalid));
    assert.throws(() => policy.requireProject(invalid));
  }
  assert.deepEqual(policy.command(child), { host: child, guest: '/workspace-native/中文 项目' });
  assert.deepEqual(policy.command('/workspace-native/中文 项目', true), policy.command(child));
  assert.deepEqual(policy.command('', true), policy.command(root));
  assert.deepEqual(policy.command('中文 项目', true), policy.command(child));
  assert.throws(() => policy.command('../dev', true));
  assert.throws(() => policy.command('/workspace-native/../dev', true));
  assert.throws(() => policy.command('/workspace-native-old', true));
  assert.equal(policy.search(child, 'source.js'), './source.js');
  assert.throws(() => policy.search(child, 'outside'));
  assert.throws(() => policy.search(legacy, file));
  const defaultProject = path.join(root, 'deepseek-harness/default-workspace');
  assert.equal(policy.ensureDefault(defaultProject), defaultProject);
  assert.equal(policy.ensureDefault(defaultProject), defaultProject);
  assert.throws(() => policy.ensureDefault(path.join(child, 'outside/nested')));
  assert.ok(!fs.existsSync(path.join(legacy, 'nested')));
  assert.equal(policy.classify(legacy), 'outside');
  assert.equal(policy.classify(child), 'inside');
  assert.equal(policy.classify('relative'), 'unknown');
  console.log('Workspace rules verified');
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}
