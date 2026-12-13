'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { createHash, randomUUID } = require('node:crypto');
const { finished, pipeline } = require('node:stream/promises');

const quote = value => "'" + value.replaceAll("'", "'\\''") + "'";

// The MCP SDK delegates stdio to the Host. Resolve only a package already
// present in the selected cwd. Never search parent projects or fetch code.
function mcpCommand(program, args, cwd) {
  if (program === 'uvx' || (program === 'uv' && args[0] === 'tool')) {
    throw new Error('鸿蒙未提供 uvx。请用 python3 启动已安装的 MCP 服务，或改用 Streamable HTTP。');
  }
  if (program !== 'npx') return [program, ...args];
  const index = ['-y', '--yes', '--no-install'].includes(args[0]) ? 1 : 0;
  const spec = /^((?:@[a-z0-9][a-z0-9._-]*\/)?[a-z0-9][a-z0-9._-]*)(?:@(\d+\.\d+\.\d+(?:-[a-zA-Z0-9.-]+)?))?$/.exec(args[index] ?? '');
  if (!spec || spec[0] !== args[index]) {
    throw new Error('鸿蒙 MCP 仅支持 npx [-y] 包名[@明确版本]，也可直接用 node 启动脚本。');
  }
  const [, name, version] = spec;
  const folder = path.join(cwd, 'node_modules', name);
  const missing = '鸿蒙 MCP 的 npx 只运行 cwd 中已安装的包。请核对 node_modules、包名和版本，或用 node 启动脚本。';
  let manifest;
  try {
    const file = path.join(folder, 'package.json');
    const stat = fs.lstatSync(file);
    if (!stat.isFile() || stat.size > 1024 * 1024 || fs.realpathSync(file) !== file) throw new Error();
    manifest = JSON.parse(fs.readFileSync(file, 'utf8'));
  } catch {
    throw new Error(missing);
  }
  if (manifest?.name !== name || (version && manifest.version !== version)) throw new Error(missing);
  const bins = manifest.bin;
  let entry;
  if (typeof bins === 'string') entry = bins;
  else if (bins && typeof bins === 'object' && !Array.isArray(bins)) {
    const key = path.basename(name);
    const targets = new Set(Object.values(bins));
    entry = targets.size === 1 ? targets.values().next().value : Object.hasOwn(bins, key) ? bins[key] : undefined;
  }
  const invalid = '鸿蒙 MCP 需要包内唯一或与包同名的 Node.js 命令入口。请检查 package.json 的 bin。';
  if (typeof entry !== 'string' || !entry || path.isAbsolute(entry)) throw new Error(invalid);
  const target = path.resolve(folder, entry);
  if (!target.startsWith(folder + path.sep)) throw new Error(invalid);
  try {
    if (fs.realpathSync(target) !== target || !fs.statSync(target).isFile()) throw new Error();
  } catch {
    throw new Error(invalid);
  }
  return ['/bin/node', './' + path.relative(cwd, target), ...args.slice(index + 1)];
}

function createPackageRunner(root, home, launch) {
  function inside(directory, target) {
    const rel = path.relative(directory, target);
    if (rel === '..' || rel.startsWith('../') || path.isAbsolute(rel)) {
      throw new Error('DSH package operation requires an application-private path');
    }
    return rel;
  }
  function guestPath(target) {
    return '/' + inside(root, target);
  }
  return (command, args, options = {}) => {
    if (!['pnpm', 'git'].includes(command) || options.stdin !== 'ignore' ||
        options.stdout === 'inherit' || options.stderr === 'inherit') {
      throw new Error('Unsupported Harmony profile package operation');
    }
    const cwd = fs.realpathSync(options.cwd);
    inside(home, cwd);
    for (const name of ['stdout', 'stderr']) {
      const file = options[name]?.file;
      if (file) {
        inside(home, path.resolve(file));
        inside(home, fs.realpathSync(path.dirname(file)));
      }
    }
    options.cancelSignal?.throwIfAborted();
    const profileHome = guestPath(home);
    const prefix = command === 'pnpm' ? [
      '/bin/node', '--require', '/dsh-harmony-pnpm-fetch.cjs', '/pnpm-harmony-v2/bin/pnpm.mjs',
    ] : ['/usr/bin/git'];
    const actionIndex = args.findIndex(arg => !arg.startsWith('-'));
    const packageAction = args[actionIndex];
    const remapped = args.map((arg, index) => {
      const match = /^(file:|link:)?(\/.*)$/.exec(arg);
      if (!match) return arg;
      const local = fs.realpathSync(match[2]);
      const guest = guestPath(local);
      // pnpm links bare directory dependencies even with the hoisted linker.
      // HarmonyOS prohibits that symlink. file: copies the local package.
      const copyDirectory = command === 'pnpm' && packageAction === 'add' &&
        index === actionIndex + 1 && !match[1] && fs.statSync(local).isDirectory();
      return (copyDirectory ? 'file:' : match[1] || '') + guest;
    });
    if (command === 'pnpm' && ['add', 'install', 'remove', 'update'].includes(packageAction)) {
      // The profile filesystem rejects symlinks, including hoisted executables.
      remapped.push('--config.node-linker=hoisted', '--config.package-import-method=copy',
        '--config.prefer-symlinked-executables=false', '--store-dir=' + profileHome + '/package-store',
        '--config.ignore-scripts=true');
    }
    const child = launch(guestPath(cwd),
      'export HOME=' + quote(profileHome) + ' GIT_TERMINAL_PROMPT=0; exec ' +
      [...prefix, ...remapped].map(quote).join(' '));
    let timedOut = false;
    let killTimer;
    const kill = () => {
      if (child.exitCode !== null || child.signalCode !== null) return;
      try { child.kill('SIGTERM'); } catch {}
      if (!killTimer) killTimer = setTimeout(() => {
        if (child.exitCode === null && child.signalCode === null) {
          try { child.kill('SIGKILL'); } catch {}
        }
      }, 1000);
    };
    options.cancelSignal?.addEventListener('abort', kill, { once: true });
    const timeout = options.timeout ? setTimeout(() => { timedOut = true; kill(); }, options.timeout) : undefined;
    const output = { stdout: '', stderr: '' };
    function stream(name) {
      const mode = options[name] ?? 'pipe';
      const readable = child[name];
      if (mode && typeof mode === 'object' && typeof mode.file === 'string') {
        return { exposed: null, done: pipeline(readable, fs.createWriteStream(mode.file, {
          flags: mode.append ? 'a' : 'w', mode: 0o600,
        })) };
      }
      if (mode === 'ignore') {
        readable.resume();
        return { exposed: null };
      }
      if (options.buffer === false) return { exposed: readable };
      readable.setEncoding('utf8');
      readable.on('data', chunk => { output[name] = (output[name] + chunk).slice(-1_048_576); });
      return { exposed: readable, done: finished(readable) };
    }
    const stdout = stream('stdout');
    const stderr = stream('stderr');
    const exit = new Promise((resolve, reject) => {
      child.once('error', reject);
      child.once('exit', (exitCode, signal) => resolve({ exitCode, signal }));
    });
    // Keep the package operation (and its lock) alive until the writer exits.
    // In particular a full disk can reject the log pipeline before pnpm exits.
    const result = Promise.all([exit, stdout.done, stderr.done]).catch(async error => {
      kill();
      await exit.catch(() => {});
      throw error;
    }).then(([status]) => ({
      ...status, ...output, failed: status.exitCode !== 0,
      timedOut, isCanceled: options.cancelSignal?.aborted ?? false,
      shortMessage: output.stderr.trim(),
    })).finally(() => {
      clearTimeout(timeout);
      clearTimeout(killTimer);
      options.cancelSignal?.removeEventListener('abort', kill);
    });
    return Object.assign(result, { pid: child.pid, kill, nodeChildProcess: child, stdout: stdout.exposed, stderr: stderr.exposed });
  };
}
function createRegistryOrigins(home, mark) {
  function fileFor(profile, name, create = false) {
    const parent = fs.realpathSync(profile);
    const base = fs.realpathSync(home);
    if (!parent.startsWith(base + path.sep)) throw new Error('Registry provenance requires an application profile');
    const managerDir = path.join(parent, '.plugin-manager');
    const registryDir = path.join(managerDir, 'registry-origins');
    for (const folder of [managerDir, registryDir]) {
      if (create) {
        try { fs.mkdirSync(folder, { mode: 0o700 }); }
        catch (error) { if (error.code !== 'EEXIST') throw error; }
      }
      if (!fs.lstatSync(folder).isDirectory()) throw new Error('Registry provenance directory cannot be redirected');
    }
    return path.join(registryDir, createHash('sha256').update(name).digest('hex') + '.json');
  }

  function validRegistry(registry) {
    if (registry === null) return true;
    if (typeof registry !== 'string') return false;
    try {
      const url = new URL(registry);
      return ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password && !url.search && !url.hash;
    } catch { return false; }
  }

  function warn(operation, error) {
    if (error?.code !== 'ENOENT') mark('package-registry-provenance-error', { operation, code: error?.code ?? 'unknown' });
  }

  return {
    read(profile, name, version) {
      if (typeof version !== 'string') return undefined;
      try {
        const file = fileFor(profile, name);
        if (!fs.lstatSync(file).isFile()) return undefined;
        const record = JSON.parse(fs.readFileSync(file, 'utf8'));
        if (record.name === name && record.version === version && validRegistry(record.registry)) return record.registry;
      } catch (error) { warn('read', error); }
      return undefined;
    },
    record(profile, name, version, registry) {
      if (typeof version !== 'string' || !validRegistry(registry)) return;
      let temporary;
      try {
        const file = fileFor(profile, name, true);
        temporary = file + '.' + randomUUID() + '.tmp';
        fs.writeFileSync(temporary, JSON.stringify({ name, version, registry }) + '\n', { flag: 'wx', mode: 0o600, flush: true });
        fs.renameSync(temporary, file);
      } catch (error) {
        warn('record', error);
      } finally {
        if (temporary) {
          try { fs.rmSync(temporary, { force: true }); } catch (error) { warn('clean', error); }
        }
      }
    },
    forget(profile, name) {
      try { fs.rmSync(fileFor(profile, name), { force: true }); }
      catch (error) { warn('forget', error); }
    },
  };
}

// dshmarket is user-installed. Only adapt its known web profile entry points,
// never edit the profile, pin a desktop profile or publish fake CLI commands.
function marketModule(root, url, result, undiciUrl, jitless) {
  const file = url.split(/[?#]/, 1)[0];
  const entry = file === root + 'index.js';
  if ((!entry && (!jitless || file !== root + 'net.js')) || result.source == null) return result;
  const source = typeof result.source === 'string' ? result.source : Buffer.from(result.source).toString();
  const unique = text => source.includes(text) && source.indexOf(text) === source.lastIndexOf(text);
  if (entry) {
    const condition = 'if (configuredDesktop || (configured === undefined && officialElectron)) {';
    if (!unique(condition) || !unique('const profileName = configured ?? launched.name;') ||
        !unique("createOfficialDesktopRuntime(() => hostCtx.get('pluginManager'), profileName, profileDirectory")) {
      return result;
    }
    // The plugin's manager branch already implements cancellation, version
    // checks and rollback. Keep its lazy lookup and the real launch directory.
    return { ...result, source: source.replace(condition,
      "if ((launched?.name === 'web' && (configured ?? 'web') === 'web') || configuredDesktop || (configured === undefined && officialElectron)) {") };
  }
  const client = "import { Agent, EnvHttpProxyAgent, fetch as undiciFetch } from 'undici';";
  const release = 'releaseHostUndiciDispatcher();';
  if (!unique(client) || !unique(release) || !unique('export async function marketFetch(url, given)')) return result;
  // The bundled client has our portable llhttp parser. With the same Agent
  // class the plugin's private dispatcher cleanup would clear the Host's own.
  return { ...result, source: source.replace(client, () =>
    client.replace("'undici'", () => JSON.stringify(undiciUrl))).replace(release, '') };
}

module.exports = { mcpCommand, createPackageRunner, createRegistryOrigins, marketModule };
