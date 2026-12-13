'use strict';

const fs = require('node:fs');
const path = require('node:path');
const guestRoot = '/workspace-native';

function outside() {
  return new Error('Harmony tool requires a path in the native DSH workspace. 请从工作区主目录选择项目。旧会话可用 /workspace-migrate 预览迁移。提高权限无法改变项目路径。');
}

function within(root, target) {
  const rel = path.relative(root, target);
  return rel !== '..' && !rel.startsWith('..' + path.sep) && !path.isAbsolute(rel);
}

function createWorkspacePolicy(directory) {
  if (fs.lstatSync(directory).isSymbolicLink()) throw outside();
  const root = fs.realpathSync(directory);
  // Recheck the real target for every operation, including paths restored from history.
  function resolve(target) {
    if (typeof target !== 'string' || !path.isAbsolute(target) || !within(root, target)) throw outside();
    const real = fs.realpathSync(target);
    if (!within(root, real)) throw outside();
    return real;
  }
  function requireDirectory(target) {
    const real = resolve(target);
    if (!fs.statSync(real).isDirectory()) throw new Error('工作区必须是文件夹。');
    return real;
  }
  function ensureDefault(target) {
    if (!path.isAbsolute(target) || !within(root, target)) throw outside();
    let current = requireDirectory(root);
    for (const name of path.relative(root, target).split(path.sep).filter(Boolean)) {
      const next = path.join(current, name);
      try {
        fs.mkdirSync(next, { mode: 0o700 });
      } catch (error) {
        if (error.code !== 'EEXIST') throw error;
      }
      current = requireDirectory(next);
    }
    return current;
  }
  function command(target, fromGuest = false) {
    // dsh-mcp-client serializes an omitted cwd as the empty string.
    if (fromGuest && target === '') target = root;
    if (typeof target !== 'string' || !target) throw outside();
    if (fromGuest && !path.isAbsolute(target)) target = path.resolve(root, target);
    if (fromGuest && (target === guestRoot || target.startsWith(guestRoot + '/'))) {
      target = path.join(root, path.posix.relative(guestRoot, target));
    }
    const host = requireDirectory(target);
    return { host, guest: path.posix.join(guestRoot, path.relative(root, host)) };
  }
  function search(cwd, target) {
    const base = requireDirectory(cwd);
    return './' + (path.relative(base, resolve(path.resolve(base, target))) || '.');
  }
  function classify(target) {
    // A prompt is advisory. Do not touch the filesystem or confer permission here.
    if (typeof target !== 'string' || !path.isAbsolute(target)) return 'unknown';
    return within(root, target) ? 'inside' : 'outside';
  }
  return Object.freeze({ root, requireDirectory, requireProject: requireDirectory, ensureDefault, command, search, classify });
}

module.exports = { createWorkspacePolicy };
