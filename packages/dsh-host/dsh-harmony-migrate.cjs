'use strict';

const { AsyncLocalStorage } = require('node:async_hooks');
const { createHash, randomBytes } = require('node:crypto');
const { constants } = require('node:fs');
const { lstat, mkdir, open, opendir, realpath } = require('node:fs/promises');
const { basename, dirname, join, resolve } = require('node:path');

const MAX_BYTES = 32 * 1024 * 1024;
const MAX_ENTRIES = 2048;
const MAX_DEPTH = 24;
const PREVIEW_MS = 120_000;
const RESERVED = new Set([
  'accounts', 'auth', 'agents', 'agent', 'cache', 'skills', 'logs', 'config', 'history', 'storage', 'workspaces', 'mcp', 'liveshare', 'profiles', 'profile', 'sessions', 'attachments', 'plugins', 'credentials',
  'settings', 'secrets', 'tmp', 'home', 'workspace-native', 'native-benchmark-home',
]);
const USAGE = '用法：/workspace-migrate preview、/workspace-migrate confirm <确认码>、/workspace-migrate rollback。';

class MigrationError extends Error {}

function requireDirectory(info) {
  if (!info.isDirectory()) throw new MigrationError('目录无效，链接与特殊文件不允许迁移。');
}

async function scan(root, signal, destination) {
  const hash = createHash('sha256');
  const buffer = Buffer.alloc(64 * 1024);
  let entries = 0;
  let bytes = 0;

  async function visit(path, parts) {
    signal.throwIfAborted();
    if (parts.length > MAX_DEPTH || ++entries > MAX_ENTRIES) throw new MigrationError('项目超过目录深度或条目上限。');
    if (await realpath(path) !== path) throw new MigrationError('链接不允许迁移。');
    const info = await lstat(path);
    const target = destination === undefined ? undefined : join(destination, ...parts);
    if (target !== undefined && parts.length && await realpath(dirname(target)) !== dirname(target)) {
      throw new MigrationError('目标父目录发生变化。');
    }
    if (info.isDirectory()) {
      hash.update(JSON.stringify(['directory', parts]));
      if (parts.length && target !== undefined) await mkdir(target, { mode: 0o700 });
      const names = [];
      for await (const entry of await opendir(path)) {
        signal.throwIfAborted();
        if (entries + names.length >= MAX_ENTRIES) throw new MigrationError('项目超过条目上限。');
        if (['.ssh', '.gnupg', '.aws'].includes(entry.name.toLowerCase())) {
          throw new MigrationError('项目包含凭据目录，无法迁移。');
        }
        names.push(entry.name);
      }
      for (const name of names.sort()) await visit(join(path, name), [...parts, name]);
      return;
    }
    if (!info.isFile() || info.nlink !== 1 || parts.length === 0) {
      throw new MigrationError('链接与特殊文件不允许迁移。');
    }
    if (bytes + info.size > MAX_BYTES) throw new MigrationError('项目超过 32 MiB 上限。');
    const input = await open(path, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK);
    try {
      const opened = await input.stat();
      if (!opened.isFile() || opened.nlink !== 1 || opened.dev !== info.dev || opened.ino !== info.ino) {
        throw new MigrationError('文件在读取前发生变化，请重新预览。');
      }
      const fileHash = createHash('sha256');
      const output = target === undefined ? undefined : await open(target, 'wx', info.mode & 0o700);
      let size = 0;
      try {
        for (;;) {
          signal.throwIfAborted();
          const { bytesRead } = await input.read(buffer, 0, buffer.length, null);
          if (!bytesRead) break;
          size += bytesRead;
          bytes += bytesRead;
          if (bytes > MAX_BYTES || size > info.size) throw new MigrationError('文件在读取时发生变化，请重新预览。');
          const data = buffer.subarray(0, bytesRead);
          fileHash.update(data);
          await output?.writeFile(data);
        }
      } finally {
        await output?.close();
      }
      if (size !== info.size) throw new MigrationError('文件在读取时发生变化，请重新预览。');
      hash.update(JSON.stringify(['file', parts, size, fileHash.digest('hex')]));
    } finally {
      await input.close();
    }
  }

  await visit(root, []);
  return { hash: hash.digest('hex'), entries: entries - 1, bytes };
}

function createWorkspaceMigration(workspace) {
  const legacyRoot = join(dirname(workspace.root), 'native-benchmark-home');
  const previews = new WeakMap();
  // Derive the return path only from the original session, never a command argument.
  const targetFor = session => {
    const suffix = createHash('sha256').update(session.id).digest('hex').slice(0, 12);
    return join(workspace.root, basename(session.header.cwd) + '-' + suffix);
  };
  const active = new WeakSet();
  const rollbackAccess = new AsyncLocalStorage();

  async function legacyDirectory(path) {
    const name = basename(path);
    if (dirname(path) !== legacyRoot || name.startsWith('.') || RESERVED.has(name.toLowerCase())) {
      throw new MigrationError('当前目录不是可迁移的旧项目。');
    }
    requireDirectory(await lstat(path));
    if (await realpath(path) !== path) throw new MigrationError('链接不允许迁移。');
    return path;
  }

  const plugin = {
    name: 'harmony-workspace-migrate',
    inject: ['commands', 'workingDirectory', 'workspaceRegistry', 'sessions'],
    allowsRollback(agent, path) {
      const grant = rollbackAccess.getStore();
      return grant?.active === true && grant.agent === agent && grant.path === path;
    },
    apply(ctx) {
      ctx.on('working-directory/access', ({ agent, path, signal }, next) => {
        signal.throwIfAborted();
        if (path !== null && ctx.workingDirectory.host(agent.session) === undefined &&
            !plugin.allowsRollback(agent, path)) {
          const target = resolve(ctx.workingDirectory.get(agent.session), path);
          workspace.requireProject(target);
        }
        return next();
      });
      // DSH admits user commands through its owner-only commands/execute endpoint.
      // Agents and model tools do not get a separate migration entry point.
      async function checkpoint(session) {
        // A slash command can finish between ordinary turn checkpoints.
        try {
          if (await ctx.sessions.flush(session)) return;
        } catch {}
        throw new MigrationError('已切换目录，但未确认保存。重启后请核对当前工作目录。');
      }
      ctx.commands.register({
        name: 'workspace-migrate',
        input: { hint: 'preview | confirm <确认码> | rollback' },
        description: '预览、确认复制旧项目，或回退当前会话目录',
        input: { hint: 'preview | confirm <确认码> | rollback' },
        recordInput: false,
        async handler({ agent, rawInput, signal }) {
          const session = agent?.session;
          const principal = ctx.invocation?.peer?.principal;
          if ((principal && principal.kind !== 'owner') || !session?.header?.cwd || agent.status === 'running' || ctx.workingDirectory.host(session) !== undefined) {
            return { kind: 'error', text: '此命令仅供本机所有者在当前本地会话运行。' };
          }
          if (active.has(session)) return { kind: 'error', text: '当前会话已有迁移请求。' };
          active.add(session);
          let copied = false;
          try {
            signal.throwIfAborted();
            const cwd = ctx.workingDirectory.get(session);
            const [action, token, extra] = (rawInput.trim() || 'preview').split(/\s+/u);
            const original = session.header.cwd;
            if (!ctx.workspaceRegistry.list().some(project => project.path === original && project.sessionIds.includes(session.id))) {
              throw new MigrationError('当前会话不属于这个已登记的旧项目。');
            }
            if (action === 'rollback' && token === undefined) {
              const migration = { source: original, target: targetFor(session) };
              if (cwd !== migration.target) throw new MigrationError('当前会话没有可回退的迁移。');
              await legacyDirectory(migration.source);
              if (ctx.workingDirectory.get(session) !== cwd || ctx.workingDirectory.host(session) !== undefined) {
                throw new MigrationError('会话目录或执行主机已变更。');
              }
              const grant = { agent, path: migration.source, active: true };
              try {
                await rollbackAccess.run(grant, () => ctx.workingDirectory.set(agent, migration.source, signal));
              } finally {
                grant.active = false;
              }
              previews.delete(session);
              await checkpoint(session);
              return { kind: 'success', text: '已切回原目录，迁移副本仍保留。' };
            }
            if (!(action === 'preview' && token === undefined) && !(action === 'confirm' && token && !extra)) {
              throw new MigrationError(USAGE);
            }
            if (action === 'preview') previews.delete(session);
            const plan = previews.get(session);
            if (action === 'confirm' && (!plan || plan.token !== token || plan.source !== cwd || Date.now() > plan.expires)) {
              throw new MigrationError('确认码已失效或会话目录已变化，请重新预览。');
            }
            if (cwd !== original) {
              throw new MigrationError('当前会话不属于这个已登记的旧项目。');
            }
            const source = await legacyDirectory(cwd);
            const target = targetFor(session);
            if (action === 'preview') {
              const snapshot = await scan(source, signal);
              const code = randomBytes(6).toString('hex');
              previews.set(session, { source, token: code, expires: Date.now() + PREVIEW_MS, hash: snapshot.hash });
              return { kind: 'success', text: `将复制到工作区内的 ${basename(target)}，共 ${snapshot.entries} 项、${snapshot.bytes} 字节，含项目隐藏文件，保留原件。请在两分钟内运行 /workspace-migrate confirm ${code}。` };
            }

            previews.delete(session);
            if ((await scan(source, signal)).hash !== plan.hash) throw new MigrationError('源内容已变化，请重新预览。');
            signal.throwIfAborted();
            const root = workspace.requireDirectory(workspace.root);
            if (root !== workspace.root) throw new MigrationError('工作区根目录已变化。');
            try {
              await mkdir(target, { mode: 0o700 });
            } catch (error) {
              if (error.code === 'EEXIST') throw new MigrationError('目标目录已存在，请先处理同名项目。');
              throw error;
            }
            copied = true;
            if ((await scan(source, signal, target)).hash !== plan.hash ||
                (await scan(source, signal)).hash !== plan.hash ||
                (await scan(target, signal)).hash !== plan.hash ||
                (await scan(source, signal)).hash !== plan.hash) {
              throw new MigrationError('源目录与副本内容校验不一致。');
            }
            if (ctx.workingDirectory.get(session) !== cwd || ctx.workingDirectory.host(session) !== undefined) {
              throw new MigrationError('会话目录或执行主机已变更。');
            }
            const canonical = workspace.requireProject(target);
            if (canonical !== target) throw new MigrationError('目标目录发生变化。');
            await ctx.workingDirectory.set(agent, canonical, signal);
            await checkpoint(session);

            return { kind: 'success', text: '副本校验通过，当前会话已切换。原项目仍保留。' };
          } catch (error) {
            const message = error instanceof MigrationError ? error.message : '无法完成迁移，请检查项目目录与访问权限。';
            return { kind: 'error', text: copied ? message + ' 已创建的副本仍保留。' : message };
          } finally {
            active.delete(session);
          }
        },
      });
    },
  };
  return plugin;
}

module.exports = createWorkspaceMigration(globalThis.__harmonyWorkspace);
