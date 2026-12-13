// Exercise the actual patched npm classes with an isolated Harmony profile.
import assert from 'node:assert/strict';
import { realpathSync, existsSync, mkdtempSync, mkdirSync, readFileSync, rmSync, symlinkSync, unlinkSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve, join } from 'node:path';
import { pathToFileURL } from 'node:url';

if (!process.argv[2]) {
  console.error('SKIP mobile-files needs the extracted DSH layer');
  process.exit(2);
}
const base = resolve(process.argv[2], 'node_modules/@deepseek-ai');
const load = name => import(pathToFileURL(join(base, 'dsh-' + name, 'lib/index.js')));
const root = realpathSync(mkdtempSync(join(tmpdir(), 'mh-mobile-')));
try {
  const home = join(root, 'native-benchmark-home');
  const cwd = join(root, 'workspace-native');
  mkdirSync(home);
  mkdirSync(cwd);
  Object.assign(process.env, { HOME: home, DSH_HOME: home, HARMONY_NATIVE_WEB_ROOT: root });
  const { resolveDshHome } = await load('home-paths');
  const { LocalFileSystem } = await load('fs-local');
  const { LocalAttachmentStore } = await load('attachment-local');
  const { default: BrowseDirectoryPicker } = await load('host-directory-picker-browse');
  const { Context } = await import(pathToFileURL(join(base, "cordis/lib/index.js")));
  const fs = new LocalFileSystem(new Context(), { cwd, diffBasisMaxBytes: 1024 });
  const picker = new BrowseDirectoryPicker(new Context(), { maxEntries: 10 }).capability();
  const { createWorkspacePolicy } = await import('../../packages/dsh-host/dsh-harmony-workspace.cjs');
  globalThis.__harmonyWorkspace = createWorkspacePolicy(cwd);
  const initial = await picker.list();
  assert.equal(initial.path, cwd);
  assert.equal(initial.home, cwd);
  assert.equal(initial.crumbs.at(-1).path, cwd);
  const project = await picker.createDirectory(initial.path, 'project');
  assert.equal(project, join(cwd, 'project'));
  assert.ok((await picker.list(initial.path)).entries.some(entry => entry.path === project));
  const child = await picker.list(project);
  assert.equal(child.home, cwd);
  assert.deepEqual(child.crumbs.slice(-2).map(crumb => crumb.path), [cwd, project]);
  assert.deepEqual(initial.crumbs.map(crumb => crumb.path), [cwd]);
  symlinkSync(home, join(cwd, 'escape'));
  symlinkSync(project, join(cwd, 'shortcut'));
  assert.ok(!(await picker.list()).entries.some(e => e.name === 'escape'));
  for (const invalid of [home, join(cwd, 'escape')]) {
    await assert.rejects(picker.list(invalid), { code: 'directory-unreadable' });
    await assert.rejects(picker.createDirectory(invalid, 'new'), { code: 'directory-create-failed' });
    assert.ok(!existsSync(join(home, 'new')));
  }
  const { WorkspaceRegistry } = await load('workspace');
  const { WorkspaceController } = await load('api-workspace-controller');
  const registry = Object.create(WorkspaceRegistry.prototype);
  const history = { id: 'old' };
  const state = { workspaceIds: [], archivedSessionIds: [] };
  Object.assign(registry, {
    enqueueOperation: op => Promise.resolve().then(op),
    requireState: () => state,
    createCanonical: (...args) => args,
    entities: new Map([['old', history]]),
    listStoredHeaders: async () => [],
  });
  Object.defineProperty(registry, 'ctx', { value: { get: () => ({ list: () => [] }) } });
  assert.deepEqual(await registry.create(join(cwd, 'shortcut'), 'title'), [project, 'title']);
  await assert.rejects(registry.create(home), /Harmony tool requires/);
  const defaultPath = join(cwd, 'deepseek-harness', 'default-workspace');
  assert.deepEqual(await registry.initializeDefault(async () => defaultPath), [defaultPath, 'default-workspace', true]);
  await assert.rejects(registry.initializeDefault(async () => join(home, 'new')), /Harmony tool requires/);
  assert.equal(existsSync(join(home, 'new')), false);

  state.defaultWorkspaceId = 'old';
  assert.equal(await registry.initializeDefault(async () => assert.fail('resolved an already initialized default')), history);
  assert.equal(registry.get('old'), history);
  const ctx = new Context();
  ctx.provide('workspaceRegistry', { archivedSessionIds: [], pinnedSessionIds: [], list: () => [], resolveByPath: () => assert.fail('looked up invalid path') });
  ctx.provide('typert', { resources: { register() {} } });
  const controller = new WorkspaceController(ctx, { documentsDirectory: cwd });
  await assert.rejects(controller.create({ path: home }), /Harmony tool requires/);

  delete globalThis.__harmonyWorkspace;
  const absolute = async path => (await fs.resolve(path, { cwd })).displayPath;
  assert.equal(resolveDshHome(), home);
  assert.equal(resolveDshHome('~/.dsh'), home);
  assert.equal(await absolute('~/.dsh/skills'), join(home, 'skills'));
  assert.equal(await absolute('~/.dsh-other'), join(home, '.dsh-other'));
  assert.equal(await absolute('.dsh/skills'), join(cwd, '.dsh/skills'));
  assert.equal(await absolute('~/notes.md'), join(home, 'notes.md'));
  delete process.env.HARMONY_NATIVE_WEB_ROOT;
  assert.equal(await absolute('~/.dsh/skills'), join(home, '.dsh/skills'));
  const desktop = await picker.list();
  assert.equal(desktop.path, home);
  assert.equal(desktop.home, home);
  const store = Object.create(LocalAttachmentStore.prototype);
  store.root = join(home, 'attachments/v1');
  const name = '报表 12月.pdf';
  const one = await store.saveFile({ name:'file:///storage/Downloads/' + name, data:Buffer.from('a') });
  const two = await store.saveFile({ name, data:Buffer.from('b') });
  const path = store.fileHostPath(one);
  assert.equal(one.name, name);
  assert.notEqual(path, store.fileHostPath(two));
  assert.equal(readFileSync(path, 'utf8'), 'a');
  assert.equal(store.fileHostPath(JSON.parse(JSON.stringify(one))), path);
  assert.equal(store.fileHostPath({ ...one, bytes:7 }), undefined);
  assert.equal(store.fileHostPath({ ...one, attachmentId:'sha256:' + '0'.repeat(64) }), undefined);
  assert.equal(store.imageHostPath({ attachmentId:one.attachmentId }), undefined);
  unlinkSync(path);
  assert.equal(store.fileHostPath(one), undefined);
  symlinkSync(store.fileHostPath(two), path);
  assert.equal(store.fileHostPath(one), undefined);
  assert.throws(() => store.fileHostPath({ ...one, name:'../x' }));
  console.log('Verified project browsing, mobile home, workspace isolation, file identity, missing and substituted objects');
} finally {
  rmSync(root, { recursive:true, force:true });
}

// File Manager advertises typed documents under general.object. A general.file
// declaration alone loses TXT/PDF before the receiving ability is even started.
const profile = JSON.parse(readFileSync(new URL('../../apps/harmonyos/entry/src/main/module.json5', import.meta.url)));
const entry = profile.module.abilities.find(ability => ability.name === 'EntryAbility');
const receiver = entry.skills.find(skill => skill.actions.includes('ohos.want.action.sendData'));
for (const utd of ['general.file', 'general.object']) {
  assert.ok(receiver?.uris.some(uri => uri.scheme === 'file' && uri.utd === utd && uri.maxFileSupported === 9));
}

// Use the packaged presentation helper and the actual schema default. A private
// registry or a failed connection must not be mistaken for a lookup timeout.
const lib = (pkg, file) => readFileSync(join(base, 'dsh-' + pkg, 'lib', file + '.js'), 'utf8');
const manager = lib('plugin-manager', 'index');
const ui = lib('client-ui-plugin-manager', 'client');
const sentence = ui.slice(ui.indexOf('function inputProblemSentence('), ui.indexOf('function registryList('));
const describe = (await import('node:vm')).runInNewContext(
  sentence + '\ninputProblemSentence', { registryList: () => 'sources', INPUT_PROBLEM_KEYS: {network:'installProblemNetwork'} });
for (const registries of [[null], [null, 'https://registry.npmmirror.com/']]) {
  const message = reason => describe({ problem: 'network', reason, registries }, key => key);
  assert.equal(message('pnpm view timed out after 20000ms'), 'installFailureTimeout');
  assert.equal(message('getaddrinfo ENOTFOUND'), registries.length > 1 ? 'installProblemNetworkAll' : 'installProblemNetwork');
}
assert.match(manager.match(/inspectTimeoutMs: [^,]+/)?.[0] ?? '', /\.default\(60000\)$/);
const composer = lib('client-ui-conversation', 'client');
assert.ok(composer.includes('function MobileImageStatus('));
assert.ok(composer.includes('||machineBusy||uploadsPending'));
