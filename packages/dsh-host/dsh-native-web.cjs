'use strict';
const fs = require('node:fs');
const { randomUUID } = require('node:crypto');
const http = require('node:http');
const { Socket } = require('node:net');
const { spawn } = require('node:child_process');
const { EventEmitter } = require('node:events');
const os = require('node:os');
const { constants } = os;
const { Module, registerHooks, syncBuiltinESMExports } = require('node:module');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { performance } = require('node:perf_hooks');
const started = performance.now();
const mode = process.argv[2];
if (mode !== 'normal' && mode !== 'safe') throw new Error('Invalid Harmony Host boot mode');
const safeMode = mode === 'safe';
const root = __dirname;
const appGalleryPatch = path.join(root, 'appgallery.patch.yml');
const appGallery = fs.existsSync(appGalleryPatch);
const restrictedMode = safeMode || appGallery;
if (!restrictedMode) require('./dsh-harmony-activity.cjs');
const dsh = path.join(root, '.dsh-0.3.0-rc.1/dsh/node_modules');
const cli = path.join(dsh, '@deepseek-ai/dsh/lib/bin.js');
const home = path.join(root, 'native-benchmark-home');
const workspace = path.join(root, 'workspace-native');
const ripgrep = path.join(dsh, '@vscode/ripgrep-linux-arm64/bin/rg');
const timeline = path.join(root, 'tmp/dsh-native-timeline.log');
const launchFile = path.join(root, 'tmp/dsh-client-native-launch');
const base = 'http://127.0.0.1:19592/';
const ms = () => Math.round(performance.now() - started);
function mark(event, details = {}) {
  fs.appendFileSync(timeline, JSON.stringify({ event, ms: ms(), ...details }) + '\n', { mode: 0o600 });
}
function fail(error) {
  mark('failed', { error: String(error?.stack ?? error)
    .replace(/token=[^\s"'&]+/g, 'token=[redacted]').replace(/sk-[a-z0-9]{32}/gi, '[redacted]').slice(0, 2500) });
}
function addon(name) {
  const module = { exports: {} };
  process.dlopen(module, name);
  return module.exports;
}
function replacePinned(source, point, replacement) {
  if (source.split(point).length !== 2) throw new Error('Unexpected pinned native integration source');
  return source.replace(point, replacement);
}
const editableStoreSettings = new Set([
  'ui-settings-general', 'llm-pi-ai', 'llm-deepseek', 'agent-default-model',
  'agent-preset-registry', 'subagent-model-selection-settings',
]);
function isPlainSetting(value) {
  if (value === null || ['string', 'number', 'boolean'].includes(typeof value)) return true;
  if (Array.isArray(value)) return value.every(isPlainSetting);
  return typeof value === 'object' && Object.getPrototypeOf(value) === Object.prototype &&
    Object.entries(value).every(([key, item]) =>
      !['__jsExpr', '__proto__', 'constructor', 'prototype'].includes(key) && isPlainSetting(item));
}
function appGallerySettings(patches) {
  return patches.filter(patch => patch && editableStoreSettings.has(patch.id) && !patch.insert &&
    Object.hasOwn(patch, 'config') && isPlainSetting(patch.config))
    .map(({ id, config }) => ({ id, config }));
}
function unavailable(message) {
  return () => { throw new Error(message); };
}
function patchProfileFetch(source, proxyUrl, undiciUrl, call) {
  const adapter = `
import { proxyRouteFor as harmonyProxyRouteFor } from ${JSON.stringify(proxyUrl)};
async function harmonyProfileFetch(url, init) {
  const route = harmonyProxyRouteFor(new URL(url));
  if (!route.proxied) return fetch(url, init);
  const { fetch: routedFetch } = await import(${JSON.stringify(undiciUrl)});
  return routedFetch(url, { ...init, dispatcher: route.dispatcher });
}
`;
  return adapter + replacePinned(source, call, call.replace('fetch(', 'harmonyProfileFetch('));
}
function patchWorkspaceDependencies(source) {
  const resolver = 'async function resolvePrimaryRuntime(source) {';
  const patched = replacePinned(source, resolver, resolver + `
  if (source === ${JSON.stringify(root)}) {
    const guest = JSON.parse(await readFile(join(source, "dsh-harmony-workspace-deps.json"), "utf8"));
    await validatePayloadEntries({
      ...guest,
      python: join(source, guest.python), node: join(source, guest.node), pnpm: join(source, guest.pnpm),
      pythonPackages: join(source, guest.pythonPackages), nodePackages: join(source, guest.nodePackages),
    });
    return guest;
  }
`);
  return replacePinned(patched,
    'Use these libraries for Office files unless the user or workspace instructions select another environment. When Node.js and pnpm paths are returned, run pnpm with that Node executable and pnpm script path. This does not change PATH or package-manager settings.',
    'The bundled versions are inventory only. They do not prove imports or operations work. In Mobile Harness these are Alpine paths. Use approved Bash to check just the needed operation. Prefer the project environment, or managed Bash pnpm for local pure JS dependencies. This tool does not install anything or change PATH.');
}
function adaptMinimalPreset(config) {
  if (config.id !== 'minimal') return config;
  const group = config.plugins.find(row => row.id === 'persistent-shell' && row.group);
  if (!Array.isArray(group?.config)) return config;
  const backend = group.config.find(row => row.id === 'terminal-bash' &&
    row.name === '@deepseek-ai/dsh-terminal-bash');
  if (!backend || backend.config?.shellPath || backend.config?.shellArgs?.length ||
      (backend.config?.backendType ?? 'shell') !== 'shell') return config;
  const adapted = group.config.map(row => {
    if (row === backend) {
      return { ...row, name: path.join(root, 'dsh-harmony-bash-pipe.mjs'), config: {} };
    }
    if (row.id !== 'persistent-bash' || row.name !== '@deepseek-ai/dsh-tool-bash-persistent') return row;
    return { ...row, config: { ...row.config,
      description: (row.config?.description ?? 'Run commands in a persistent Bash shell.') +
        '\nThis Alpine shell uses pipes and gives commands an empty stdin. It requires a session with explicitly selected full access.' } };
  });
  return { ...config, plugins: config.plugins.map(row => row === group ? { ...group, config: adapted } : row) };
}
function patchWorkflow(source) {
  const start = '\t\t\tif (this.runtime.sandboxMode === void 0 && this.policy.mode';
  const end = '\t\t\tthis.terminal = true;';
  const index = source.indexOf(start);
  const stop = source.indexOf(end, index);
  if (index < 0 || stop < 0 || source.indexOf(start, index + 1) !== -1 ||
      !source.slice(index, stop).includes('const outcome = await this.runtime.run(this.runtime.resolve({')) {
    throw new Error('Unexpected pinned workflow-ptc execution entry');
  }
  return source.slice(0, index) +
    '\t\t\tconst outcome = await globalThis.__harmonyWorkflowRun(this.bindings(), this.controller.signal);\n' +
    source.slice(stop);
}
function patchPtc(source) {
  const start = '\t\tconst executable = await this.ctx.subprocess.resolveExecutable';
  const end = '\t\tthis.handle = handle;';
  const index = source.indexOf(start);
  const stop = source.indexOf(end, index);
  if (index < 0 || stop < 0 || source.indexOf(start, index + 1) !== -1 ||
      !source.slice(index, stop).includes('const handle = this.ctx.subprocess.spawn({')) {
    throw new Error('Unexpected pinned PTC worker entry');
  }
  const replacement = `    if (this.closed) return;
    let handle;
    try {
      handle = globalThis.__harmonyPtc.launch(cwd, this.policy, this.config, this.controller.signal);
    } catch (error) {
      throw new SandboxUnavailableError(this.policy.mode, String(error?.message ?? error));
    }
    this.confined = {
      argv: ["harmonyos-ptc"], enforcement: "partial",
      denialSignatures: ["permission denied", "eacces", "eperm", "exdev"],
      runnerFailureRules: [],
    };
`;
  const patched = replacePinned(source.slice(0, index) + replacement + source.slice(stop),
    'import { stripTypeScriptTypes } from "node:module";',
    'const stripTypeScriptTypes = globalThis.__harmonyPtc.strip;');
  return replacePinned(patched, 'validateConfig(this.config);\n\t\tthis.processes = new PolicyProcesses(ctx);',
    'validateConfig(this.config);\n\t\tglobalThis.__harmonySharedPtc.trustRuntime(this);\n\t\tthis.processes = new PolicyProcesses(ctx);');
}
function patchSharedPtcExecutor(source) {
  let patched = replacePinned(source, 'let policy = standingPolicy;', `const shareGrant = globalThis.__harmonySharedPtc.take(exec.token);
    let policy = standingPolicy;
    if (shareGrant !== undefined) {
      let provider = runtime;
      while (provider[symbols.original] !== undefined) provider = provider[symbols.original];
      policy = await globalThis.__harmonySharedPtc.restrict(provider, standingPolicy, shareGrant, args, callSignal);
    }`);
  return replacePinned(patched, 'stateOwner = policy?.mode === standingPolicy?.mode ? exec.agent : void 0;',
    'stateOwner = shareGrant === void 0 && policy?.mode === standingPolicy?.mode ? exec.agent : void 0;');
}
function patchLivesharePolicies(source) {
  let patched = replacePinned(source, 'noteViewerTurn(String(agent.session.id), turn, requests.length > 0);',
    `noteViewerTurn(String(agent.session.id), turn, requests.length > 0);
    globalThis.__harmonySharedPtc.observeTurn(agent.session, turn, requests.length === 0 ? undefined : permission =>
      requests.every(origin => externalTargetAllowed(agent.session.id, origin) &&
        (permission === "read" || relay.drivableModeOf(origin.shareId) === "write")));`);
  patched = replacePinned(patched, 'if (execution.name === "run_code") return void 0;', `if (execution.name === "run_code") {
    globalThis.__harmonySharedPtc.capture(execution.token, async () => {
      await target.refreshAuthorization?.();
      const permission = globalThis.__harmonySharedPtc.permissions(execution.agent?.session);
      return { ...permission, root: fs.processPath(target.grantedRoot), fork: false };
    });
    return void 0;
  }`);
  patched = replacePinned(patched, 'verdictSource: async (execution) => {\n\t\t\tconst { token } = execution;',
    `verdictSource: async (execution) => {
      const { token } = execution;
      if (execution.name === "run_code") globalThis.__harmonySharedPtc.capture(token, async () => {
        await target.refreshAuthorized?.();
        return { root: fs.processPath(target.grantedRoot), fork: true,
          admitted: target.authorized?.("run_code") === true,
          writable: target.write === true && target.authorized?.("write") === true };
      });`);
  const gate = 'if (!gate.mayWrite())';
  if (patched.split(gate).length !== 5) throw new Error('Unexpected pinned LiveShare write checks');
  return patched.replaceAll(gate,
    'if (!gate.mayWrite() || !globalThis.__harmonySharedPtc.canSourceWrite(exec.agent?.session))');
}
function patchCompaction(source) {
  // A failed request can end with runtime-context or time-context messages.
  // Those are part of the active turn and must not hide its real user input.
  let patched = replacePinned(source,
    'function selectCompactableRange(session, measurement, retainTokens) {',
    'function selectCompactableRange(session, measurement, retainTokens, protectActiveTurn = false) {');
  const guard = '\tif (keepFromIdx <= firstIdx) return null;\n\twhile (keepFromIdx > firstIdx) {';
  patched = replacePinned(patched, guard, `\tif (protectActiveTurn) {
    for (let seq = session.seq - 1; seq >= 0; seq -= 1) {
      const event = session.eventAt(seq);
      if (event?.type === "turn/end") break;
      if (event?.type !== "turn/start") continue;
      const firstActive = surfaceNodes.findIndex((node, index) => index >= firstIdx && node > seq);
      if (firstActive >= 0) keepFromIdx = Math.min(keepFromIdx, firstActive);
      break;
    }
  }
` + guard);
  return replacePinned(patched,
    'case "context-overflow": {\n\t\t\t\tthis.ctx.get("toolResultPruner")?.pruneSession(agent.session);\n\t\t\t\tconst measurement = this.ctx.tokenMeter.measure(agent.session);\n\t\t\t\tconst range = selectCompactableRange(agent.session, measurement, 0);',
    'case "context-overflow": {\n\t\t\t\tthis.ctx.get("toolResultPruner")?.pruneSession(agent.session);\n\t\t\t\tconst measurement = this.ctx.tokenMeter.measure(agent.session);\n\t\t\t\tconst range = selectCompactableRange(agent.session, measurement, 0, true);');
}
function quoteShellArgument(value) {
  if (typeof value !== 'string' || value.includes('\0')) throw new TypeError('Invalid command argument');
  return "'" + value.replaceAll("'", "'\\''") + "'";
}
function installProotSpawn(workspace) {
  const bridge = addon('libdshshell.so');
  const allowedRoot = fs.realpathSync(workspace);
  // A sparse root outside Alpine prevents PRoot's rootfs reverse-translation
  // rule from stripping native prefixes out of Git control files/file URLs.
  // Data remains in Alpine; native launcher bindings fill this empty anchor.
  const hostRoot = path.join(path.dirname(root), 'dsh-subprocess-root');
  if (!safeMode) {
    fs.mkdirSync(hostRoot, { recursive: true, mode: 0o700 });
    if (fs.lstatSync(hostRoot).isSymbolicLink() || !fs.lstatSync(hostRoot).isDirectory()) {
      throw new Error('Invalid Harmony subprocess root');
    }
  }
  const signals = new Map(Object.entries(constants.signals).map(([name, value]) => [value, name]));
  globalThis.__harmonyHostSpawn = (program, args, options) => {
    if (safeMode) throw new Error('Guest subprocesses are disabled in HarmonyOS recovery mode');
    // Keep the existing bounded search adapter and its signed /bin/rg mapping.
    if (program === 'bash' || program === '/bin/bash' || program === ripgrep) {
      return globalThis.__harmonyProotSpawn(program, args, options);
    }
    if (!Array.isArray(options.stdio) || options.stdio.length !== 3 ||
        !['ignore', 'pipe'].includes(options.stdio[0]) ||
        options.stdio.slice(1).some(mode => !['pipe', 'inherit'].includes(mode))) {
      throw new Error('Harmony subprocess supports standard input/output pipes; extra control descriptors are unavailable');
    }
    const cwd = fs.realpathSync(options.cwd);
    relativeInWorkspace(allowedRoot, cwd);
    const environment = Object.entries(options.env ?? {}).flatMap(([key, value]) => {
      if (value === undefined) return [];
      if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(key) || /^(?:HARMONY_|PROOT_|LD_)/.test(key) ||
          typeof value !== 'string' || value.includes('\0')) {
        throw new TypeError('Invalid or reserved Harmony subprocess environment variable');
      }
      return [key + '=' + value];
    });
    const child = launchGuest(cwd, 'exec -- ' + [program, ...args].map(quoteShellArgument).join(' '), environment, true);
    if (options.stdio[0] === 'ignore') child.stdin.end();
    for (const [index, destination] of [[1, process.stdout], [2, process.stderr]]) {
      if (options.stdio[index] === 'inherit') {
        child.stdio[index].pipe(destination, { end: false });
        child.stdio[index] = null;
        child[index === 1 ? 'stdout' : 'stderr'] = null;
      }
    }
    return child;
  };
  // Installed once for the MCP SDK stdio transport and Office launcher.
  globalThis.__harmonyMcpSpawn = (program, args, options) => {
    if (safeMode) throw new Error('Local MCP servers are disabled in HarmonyOS recovery mode');
    if (typeof program !== 'string' || program.length === 0) throw new TypeError('Expected an MCP command');
    const requested = options.cwd || allowedRoot;
    const hostCwd = requested === '/workspace-native' || requested.startsWith('/workspace-native/')
      ? path.join(allowedRoot, path.posix.relative('/workspace-native', requested))
      : path.resolve(allowedRoot, requested);
    const cwd = fs.realpathSync(hostCwd);
    const guest = path.posix.join('/workspace-native', relativeInWorkspace(allowedRoot, cwd));
    const environment = Object.entries(options.env ?? {}).map(([key, value]) => {
      if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(key) ||
          /^(?:HARMONY_|PROOT_|LD_)/.test(key) ||
          ['BASH_ENV', 'ENV', 'NODE_OPTIONS', 'PATH', 'HOME', 'DSH_HOME', 'TMPDIR'].includes(key) ||
          typeof value !== 'string' || value.includes('\0')) {
        throw new TypeError('Invalid or reserved MCP environment variable');
      }
      return key + '=' + value;
    });
    const { mcpCommand } = require(path.join(root, 'dsh-harmony-package.cjs'));
    return launchGuest(guest, 'exec -- ' + mcpCommand(program, args, cwd).map(quoteShellArgument).join(' '), environment);
  };
  globalThis.__harmonyProotSpawn = (program, args, options) => {
    if (program !== 'bash' && program !== '/bin/bash' && program !== ripgrep) return spawn(program, args, options);
    if (options.stdio.join(',') !== 'ignore,pipe,pipe') throw new Error('Harmony tools require captured output');
    const cwd = fs.realpathSync(options.cwd);
    const guest = path.posix.join('/workspace-native', relativeInWorkspace(allowedRoot, cwd));
    let command;
    if (program === ripgrep) {
      const separator = args.indexOf('--');
      const flags = separator < 0 ? args : args.slice(0, separator);
      if (flags[0] !== '--no-config' || !['--files', '--json'].includes(flags[1]) ||
          flags.slice(2).some(value => !/^--(?:glob=|regexp=|sort=modified$|no-ignore$|hidden$)/.test(value)) ||
          (separator >= 0 && args.length !== separator + 2)) {
        throw new Error('Unsupported Harmony ripgrep argument vector');
      }
      if (separator >= 0) {
        const requested = fs.realpathSync(path.resolve(cwd, args[separator + 1]));
        relativeInWorkspace(allowedRoot, requested);
        flags.push('--', './' + (path.relative(cwd, requested) || '.'));
      }
      command = 'exec /bin/rg ' + flags.map(quoteShellArgument).join(' ');
    } else {
      if (args.length !== 2 || args[0] !== '-c') throw new Error('Harmony Bash requires one non-interactive command');
      command = args[1];
    }
    return launchGuest(guest, command);
  };
  function launchGuest(guest, command, environment, host = false) {
    const streaming = environment !== undefined;
    const launched = streaming
      ? bridge.launchPiped(path.dirname(root), guest, command, environment)
      : bridge.launch(path.dirname(root), guest, command);
    const child = new EventEmitter();
    child.pid = launched.pid;
    if (host) mark('host-subprocess-started', { pid: child.pid });
    child.exitCode = null;
    child.signalCode = null;
    child.stdin = streaming ? new Socket({ fd: launched.stdinFd, readable: false, writable: true }) : null;
    child.stdout = streaming ? new Socket({ fd: launched.stdoutFd, readable: true, writable: false })
      : fs.createReadStream(null, { fd: launched.stdoutFd });
    child.stderr = streaming ? new Socket({ fd: launched.stderrFd, readable: true, writable: false })
      : fs.createReadStream(null, { fd: launched.stderrFd });
    child.stdio = [child.stdin, child.stdout, child.stderr];
    let exited = false;
    child.kill = (signal = 'SIGTERM') => {
      if (exited) return false;
      try {
        return process.kill(-child.pid, signal);
      } catch (error) {
        if (error?.code === 'ESRCH') return false;
        throw error;
      }
    };
    if (streaming) {
      // The MCP SDK expects the ChildProcess lifecycle: exit first, then close after output.
      const streamsClosed = Promise.all([child.stdout, child.stderr].map(stream =>
        new Promise(resolve => stream.once('close', resolve))));
      child.once('exit', () => {
        child.stdin.destroy();
        void streamsClosed.then(() => child.emit('close', child.exitCode, child.signalCode));
      });
      child.stderr.on('error', () => {});
      child.stderr.resume();
      queueMicrotask(() => child.emit('spawn'));
    }
    const timer = setInterval(() => {
      let result;
      try {
        result = bridge.pollExit(child.pid);
        if (!result) return;
        clearInterval(timer);
        exited = true;
        if (host) mark('host-subprocess-reaped', { pid: child.pid });
        child.exitCode = result.exitCode < 0 ? null : result.exitCode;
        child.signalCode = signals.get(result.signal) ?? null;
        if (child.exitCode === 0) {
          const status = Buffer.alloc(3);
          const count = fs.readSync(launched.statusFd, status);
          // The native launcher returns an ASCII exit code followed by binary
          // padding in a 3-byte status cell (e.g. "0\0\x18").
          const digits = status.toString('latin1').replace(/\D/g, '');
          if (count < 1 || digits.length === 0 || Number(digits) > 255) {
            throw new Error('Bash exited without a valid command status');
          }
          child.exitCode = Number(digits);
        }
      } catch (error) {
        clearInterval(timer);
        exited = true;
        if (!result) fs.closeSync(launched.statusFd);
        child.emit('error', error);
        if (streaming) {
          for (const stream of child.stdio) stream?.destroy();
          child.emit('exit', child.exitCode, child.signalCode);
        }
        return;
      } finally {
        if (result) fs.closeSync(launched.statusFd);
      }
      child.emit('exit', child.exitCode, child.signalCode);
    }, 25);
    return child;
  }
  globalThis.__harmonyPackagedShell = (command, environment) => {
    const commandLine = environment && environment.length
      ? 'exec env ' + environment.map(quoteShellArgument).join(' ') + ' ' + command.replace(/^exec\s+/, '')
      : command;
    return globalThis.__harmonyProotSpawn('bash', ['-c', commandLine], {
      stdio: ['ignore', 'pipe', 'pipe'], cwd: allowedRoot,
    });
  };
  return launchGuest;
}
function relativeInWorkspace(root, target) {
  const relative = path.relative(root, target);
  if (relative === '..' || relative.startsWith('../') || path.isAbsolute(relative)) {
    throw new Error('Harmony tool requires a path in the native DSH workspace. 请从工作区选择器的主目录打开项目。提高权限无法改变项目路径。');
  }
  return relative;
}
async function sortGlobPaths(paths, workdir, signal) {
  const entries = [];
  for (let offset = 0; offset < paths.length; offset += 32) {
    signal.throwIfAborted();
    const batch = await Promise.all(paths.slice(offset, offset + 32).map(async file => {
      try {
        const info = await fs.promises.lstat(path.resolve(workdir, file), { bigint: true });
        return { file, modified: info.mtimeNs };
      } catch (error) {
        if (error?.code !== 'ENOENT' && error?.code !== 'ENOTDIR') throw error;
        return null;
      }
    }));
    entries.push(...batch.filter(Boolean));
  }
  signal.throwIfAborted();
  entries.sort((a, b) => a.modified < b.modified ? -1 : a.modified > b.modified ? 1 : 0);
  return entries.map(entry => entry.file);
}
function httpGet(url, headers = {}) {
  return new Promise((resolve, reject) => {
    const request = http.get(url, { headers, agent: false }, response => {
      response.resume();
      response.on('end', () => resolve(response));
      response.on('error', reject);
    });
    request.on('error', reject);
    request.setTimeout(3000, () => request.destroy(new Error('loopback timeout')));
  });
}
async function publish(url) {
  const exchange = await httpGet(url);
  const cookie = exchange.headers['set-cookie']?.[0];
  if (exchange.statusCode !== 303 || !cookie) throw new Error('DSH token exchange failed');
  const page = await httpGet(base, { Cookie: cookie.split(';', 1)[0] });
  if (page.statusCode !== 200) throw new Error('DSH local page returned HTTP ' + page.statusCode);
  fs.writeFileSync(launchFile + '.new', JSON.stringify({ url: base, cookie }), { mode: 0o600 });
  fs.renameSync(launchFile + '.new', launchFile);
  mark('loopback-ready', { exchange: 303, page: 200 });
}
async function main() {
  fs.writeFileSync(timeline, '', { mode: 0o600 });
  mark('node-js', { platform: process.platform, node: process.version, safeMode, appGallery });
  fs.mkdirSync(home, { recursive: true });
  if (!appGallery) fs.mkdirSync(path.join(root, 'home/dsh'), { recursive: true, mode: 0o700 });
  fs.mkdirSync(workspace, { recursive: true });
  const passwd = path.join(root, 'etc/passwd');
  fs.writeFileSync(passwd + '.new', `mobile-harness:x:${process.getuid()}:${process.getgid()}:Mobile Harness:/workspace-native:/bin/bash
`, { mode: 0o644 });
  fs.renameSync(passwd + '.new', passwd);
  process.chdir(workspace);
  // This Node environment shares a process with ArkUI and system libraries.
  // Keep DSH and its .env writes off the native environ used by those threads.
  const temp = path.join(root, 'tmp');
  process.env = Object.assign(Object.create(null), process.env, {
    HOME: home, DSH_HOME: home, TMPDIR: temp,
    HARMONY_NATIVE_WEB_ROOT: root,
    DSH_TELEMETRY_DISABLED: '1', DSH_PERMISSION_MODE: 'workspace-write', NO_COLOR: '1',
  });
  // Node's native os getters still read the system environment. Give the
  // embedded Host the same private paths through its JS builtin exports.
  os.homedir = () => home;
  os.tmpdir = () => temp;
  os.homedir[Symbol.toPrimitive] = os.homedir;
  os.tmpdir[Symbol.toPrimitive] = os.tmpdir;
  syncBuiltinESMExports();

  const realLoad = Module._load;
  Module._load = function (id, ...args) {
    if (id === 'node-addon-require-builtin') {
      return { requireBuiltin: name => require(name), isAllowedInternalId: name => name.startsWith('internal/') };
    }
    return realLoad.call(this, id, ...args);
  };
  const paths = name => pathToFileURL(path.join(dsh, '@deepseek-ai', name)).href;
  const appBootUrl = paths('dsh-app-boot/lib/index.js');
  const flockUrl = paths('node-addon-system/lib/flock.js');
  const persistenceUrl = paths('dsh-session-persistence-jsonl/lib/index.js');
  const subprocessUrl = paths('dsh-subprocess-local/lib/index.js');
  const attachmentUrl = paths('dsh-attachment-local/lib/index.js');
  const searchUrl = paths('dsh-tool-fs-search/lib/index.js');
  const ripgrepUrl = paths('dsh-util-ripgrep/lib/index.js');
  const packageUrl = paths('dsh-plugin-manager/lib/index.js');
  const mcpClientUrl = paths('dsh-mcp-client/lib/index.js');
  const workflowUrl = paths('dsh-workflow-ptc/lib/index.js');
  const compactionUrl = paths('dsh-compaction-basic/lib/index.js');
  const ptcUrl = paths('dsh-ptc-runtime-node/lib/index.js');
  const ptcRegistryUrl = paths('dsh-tool-registry-ptc/lib/index.js');
  const officeUrl = paths('dsh-office-kit/lib/index.js');
  const inspectorUrl = paths('dsh-experimental-inspector/lib/index.js');
  const liveshareUrl = paths('dsh-experimental-liveshare/lib/index.js');
  const fileUploadsUrl = paths('dsh-client-file-upload/lib/index.js');
  const fileUploadSchemasUrl = paths('dsh-client-file-upload/lib/typert.host.js');
  const translatorUrl = paths('dsh-experimental-translator/lib/index.js');
  const pluginMarketUrl = paths('dsh-plugin-market/lib/index.js');
  const workspaceDependenciesUrl = paths('dsh-tool-workspace-dependencies/lib/index.js');
  const agentPresetUrl = paths('dsh-agent-preset/lib/index.js');
  const proxyUrl = paths('dsh-http-proxy/lib/index.js');
  const undiciUrl = pathToFileURL(path.join(dsh, 'undici/index.js')).href;
  const creatorUrl = paths('dsh-creation-recommendations/lib/index.js');
  const speechUrl = paths('dsh-experimental-speech-to-text-sensevoice/lib/index.js');
  const speechEntry = path.join(dsh, '@deepseek-ai/dsh-experimental-speech-to-text-sensevoice/lib/worker.js');
  globalThis.__harmonySpeechLaunch = restrictedMode
    ? () => { throw new Error('Speech workers are unavailable in this HarmonyOS mode'); }
    : require(path.join(root, 'dsh-harmony-speech.cjs')).speechLauncher(root, speechEntry, mark);
  const httpParserUrl = pathToFileURL(path.join(dsh, 'undici/lib/dispatcher/client-h1.js')).href;
  const { patchClientH1, installHostFetch } = require(path.join(root, 'dsh-harmony-http.cjs'));
  globalThis.__harmonyLlhttp = imports => require(path.join(root, 'dsh-harmony-llhttp.cjs'))(imports);
  const officeAdapter = pathToFileURL(path.join(root, 'dsh-harmony-office-entry.mjs')).href;
  const ptcEnabled = !restrictedMode && fs.readFileSync(path.join(root, 'dsh-harmony-ptc-enabled'), 'utf8') === '1';
  const liveshareMobile = restrictedMode ? undefined : require(path.join(root, 'dsh-harmony-liveshare.cjs'));
  if (liveshareMobile) globalThis.__harmonySharedPtc = liveshareMobile.createSharedPtcPolicy(mark);
  if (ptcEnabled) {
    globalThis.__harmonyPtc = require(path.join(root, 'dsh-harmony-ptc.cjs')).bindPtc(addon('libdshworkflow.so'), mark);
  }
  const mcpStdioUrl = pathToFileURL(path.join(dsh, '@modelcontextprotocol/client/dist/stdio.mjs')).href;
  const launchGuest = appGallery ? undefined : installProotSpawn(workspace);
  if (appGallery) {
    // This Host installs providers before loading their pinned upstream consumers.
    // The AppGallery variant keeps their service interfaces without guest spawning.
    globalThis.__harmonyProotSpawn = unavailable('Subprocesses are unavailable in this build');
    globalThis.__harmonyMcpSpawn = globalThis.__harmonyProotSpawn;
    globalThis.__harmonyStoreSettings = appGallerySettings;
    const { createWorkspaceSearch } = require(path.join(root, 'dsh-native-search.cjs'));
    globalThis.__harmonyWorkspaceSearch = createWorkspaceSearch(workspace, () => addon('libdshsearch.so'));
  }
  globalThis.__harmonyGh = restrictedMode
    ? () => { throw new Error('Forge is unavailable in this HarmonyOS mode'); }
    : require(path.join(root, 'dsh-harmony-forge.cjs')).createGhRunner(
      (cwd, command, environment) => globalThis.__harmonyPackagedShell(command, environment),
      quoteShellArgument);
  globalThis.__harmonyGhRunner = restrictedMode
    ? () => { throw new Error('Forge is unavailable in this HarmonyOS mode'); }
    : async (args, signal, input) => {
      const proxyEnv = {};
      for (const name of ['HTTP_PROXY', 'HTTPS_PROXY', 'NO_PROXY',
                          'http_proxy', 'https_proxy', 'no_proxy']) {
        if (typeof process.env[name] === 'string') proxyEnv[name] = process.env[name];
      }
      const result = await globalThis.__harmonyGh('gh', Array.from(args), {
        env: proxyEnv, timeout: 120000, maxBuffer: 32 * 1024 * 1024, cancelSignal: signal,
        ...(input === undefined ? {} : { input }),
      });
      if (result.isCanceled) throw signal.reason ?? new Error('gh invocation canceled');
      if (result.timedOut) throw Object.assign(new Error('gh invocation timed out'), { name: 'GhTimeoutError' });
      if (result.isMaxBuffer) throw Object.assign(new Error('gh output exceeds maxBuffer'), { name: 'GhOutputLimitError' });
      if (result.exitCode === undefined) throw Object.assign(new Error('gh could not start: ' + String(result.shortMessage)), { name: 'GhUnavailableError' });
      return { exitCode: result.exitCode, stdout: result.stdout, stderr: result.stderr };
    };
  if (!restrictedMode) {
    require(path.join(root, 'dsh-harmony-forge.cjs')).startForgeAccountBridge(root, globalThis.__harmonyGh, mark);
  }
  const officeKit = path.join(dsh, '@deepseek-ai/libreoffice-kit/lib');
  const officeRequests = path.join(root, '../mh-office');
  const officeLock = () => require(path.join(dsh, '../package.json')).mobileOffice;
  globalThis.__harmonyOffice = restrictedMode ? {
    createConverter() { throw Object.assign(new Error('Office workers are unavailable in this HarmonyOS mode'), { code: 'unavailable' }); },
  } : require(path.join(root, 'dsh-harmony-office.cjs')).createOfficeFactory(root,
    require(path.join(root, 'dsh-harmony-office-launch.cjs')).createOfficeLauncher(addon('libdshworkflow.so'), globalThis.__harmonyMcpSpawn, mark,
      () => officeLock() && (() => require(path.join(officeKit, 'mh-arkweb.cjs')).probe(officeRequests))),
    mark, pathToFileURL(path.join(officeKit, 'index.js')).href, async () => {
      // Check the current carrier, never a leftover installer from a previous variant.
      const lock = officeLock();
      if (!lock) return;
      mark('office-assets-requested');
      try {
        const status = await require(path.join(dsh, '../mh-office.cjs'))(lock, () => {
          const notice = path.join(officeRequests, 'download');
          fs.writeFileSync(notice + '.tmp', '', { mode: 0o600 });
          fs.renameSync(notice + '.tmp', notice);
          mark('office-assets-download');
        });
        mark('office-assets-ready', { status });
      } catch {
        throw Object.assign(new Error('Office 转换资源准备失败，请检查网络和剩余空间后重试。首次下载约 46 MiB。'),
          { name: 'ConversionError', code: 'unavailable' });
      }
    });
  // The attachment service probes, decodes and rechecks each encoded image.
  // Reuse the Image Kit binding across those calls for the lifetime of this Host.
  let imageFactory;
  globalThis.__harmonySharp = (...args) => {
    if (!imageFactory) {
      let runImage;
      try {
        runImage = addon('libdshimage.so').runImage;
      } catch (error) {
        if (appGallery) throw error;
        mark('image-binding-unavailable');
      }
      // Only a missing binding can use the legacy worker. Never retry invalid
      // images, failed writes or rejected dimensions through a second decoder.
      if (typeof runImage === 'function') {
        const { createNativeSharp } = require(path.join(root, 'dsh-native-image.cjs'));
        imageFactory = createNativeSharp(root, runImage);
      } else {
        if (appGallery) throw new Error('Missing native image binding');
        const { createSharp } = require(path.join(root, 'dsh-harmony-sharp.cjs'));
        imageFactory = createSharp(root, launchGuest);
      }
    }
    return imageFactory(...args);
  };
  if (!appGallery) {
    const { createPackageRunner, createRegistryOrigins } = require(path.join(root, 'dsh-harmony-package.cjs'));
    globalThis.__harmonyPackageRunner = createPackageRunner(root, home, launchGuest);
    globalThis.__harmonyRegistryOrigins = createRegistryOrigins(home, mark);
  }
  globalThis.__harmonyWorkflowRun = restrictedMode
    ? unavailable('Workflows are unavailable in this HarmonyOS mode')
    : require(path.join(root, 'dsh-harmony-workflow.cjs')).createWorkflowRunner(addon('libdshworkflow.so'), mark);
  const flock = addon('libdshflock.so').tryLock;
  const rename = addon('libdshpublish.so').renameNoReplace;
  globalThis.__harmonyWebFlock = flock;
  globalThis.__harmonyPackagedRg = ripgrep;
  globalThis.__harmonySortGlobPaths = sortGlobPaths;
  globalThis.__harmonyPublishNoReplace = (source, target) => {
    const errno = rename(source, target);
    if (errno) throw Object.assign(new Error('exclusive publish failed'), { errno, code: errno === 17 ? 'EEXIST' : 'EIO' });
  };
  globalThis.__harmonyWebRename = globalThis.__harmonyPublishNoReplace;
  globalThis.__harmonyAttachmentBoundary = (directory, filesystemRoot) =>
    directory === home ? root : filesystemRoot;
  globalThis.__harmonyAttachmentAlias = async (source, target) => {
    const temporary = path.join(path.dirname(target), '.' + randomUUID() + '.tmp');
    await fs.promises.copyFile(source, temporary, fs.constants.COPYFILE_EXCL);
    try {
      const handle = await fs.promises.open(temporary, 'r');
      try { await handle.sync(); } finally { await handle.close(); }
      globalThis.__harmonyWebRename(temporary, target);
    } finally {
      await fs.promises.rm(temporary, { force: true });
    }
  };
  // Build-time Node resolution of static imports and routed installation manifest requests.
  // The normal DSH resolver owns profile plugins, runtime imports and recovery mode.
  const prefix = pathToFileURL(dsh + '/').href;
  const index = path.join(dsh, '../mh-esm.json');
  let edges = !restrictedMode && fs.existsSync(index) ? JSON.parse(fs.readFileSync(index, 'utf8')) : null;
  let loadCount = 0;
  let loadMs = 0;
  let booting = true;
  registerHooks({
    resolve(specifier, context, nextResolve) {
      if (!appGallery && context.parentURL === officeAdapter && specifier === '@deepseek-ai/libreoffice-kit') {
        return { url: pathToFileURL(path.join(officeKit, 'index.js')).href, shortCircuit: true };
      }
      if (!appGallery && context.parentURL === officeUrl && specifier === '@deepseek-ai/libreoffice-kit') {
        return { url: officeAdapter, shortCircuit: true };
      }
      if (edges && context.parentURL?.startsWith(prefix) && context.conditions.includes('import')) {
        const target = edges[context.parentURL.slice(prefix.length)]?.[specifier];
        if (typeof target === 'string' && !target.includes('..') && !target.startsWith('/') &&
            !Object.keys(context.importAttributes ?? {}).length) {
          return { url: prefix + target, format: 'module', shortCircuit: true };
        }
      }
      return nextResolve(specifier, context);
    },
    load(url, context, nextLoad) {
      const start = performance.now();
      const result = nextLoad(url, context);
      if (url === httpParserUrl && typeof WebAssembly === 'undefined') {
        const source = typeof result.source === 'string' ? result.source : Buffer.from(result.source).toString();
        mark('http-parser-portable', { runtime: 'llhttp-js' });
        return { ...result, source: patchClientH1(source) };
      }
      if (booting) {
        loadCount++;
        loadMs += performance.now() - start;
      }
      if (restrictedMode && url === appBootUrl) {
        const source = typeof result.source === 'string' ? result.source : Buffer.from(result.source).toString();
        let patched = replacePinned(source,
          '...loadOptionalPatches(binName, join(context.home, "cordis.patch.yml")) ?? [],',
          '...[],');
        if (appGallery) {
          patched = replacePinned(patched,
            '...initialProfile?.patches ?? loadOptionalPatches(binName, context.patchPath) ?? [],',
            '...globalThis.__harmonyStoreSettings(initialProfile?.patches ?? loadOptionalPatches(binName, context.patchPath) ?? []),');
        }
        return { ...result, source: patched };
      }
      if (url === inspectorUrl) {
        const source = typeof result.source === 'string' ? result.source : Buffer.from(result.source).toString();
        const workerArgs = ['--expose-internals', '--require', path.join(root, 'dsh-harmony-inspector-worker.cjs')];
        let patched = replacePinned(source, 'execArgv: []', 'execArgv: ' + JSON.stringify(workerArgs));
        patched = replacePinned(patched, 'workerData: boot,',
          'workerData: { ...boot, harmonyInspectorWorkerUrl: new URL("./worker.js", import.meta.url).href },');
        patched = replacePinned(patched, 'for (const [key, value] of Object.entries(req.headers)) if (key.startsWith("sec-websocket-")',
          'upstream.write("X-DSH-Inspector-Token: " + handle.endpoint.client.protocol + "\\r\\n");\n' +
          'for (const [key, value] of Object.entries(req.headers)) if (key.startsWith("sec-websocket-")');
        patched = replacePinned(patched, 'console.log(`dsh inspector: ${handle.endpoint.devtoolsFrontendUrl}`);',
          'console.log("dsh inspector: /inspector/devtools/");');
        return { ...result, source: patched };
      }
      if (url === translatorUrl || url === pluginMarketUrl) {
        const source = typeof result.source === 'string' ? result.source : Buffer.from(result.source).toString();
        const call = url === translatorUrl ? 'const response = await fetch(url, {' : 'response = await fetch(url, {';
        return { ...result, source: patchProfileFetch(source, proxyUrl, undiciUrl, call) };
      }
      if (url === workspaceDependenciesUrl) {
        const source = typeof result.source === 'string' ? result.source : Buffer.from(result.source).toString();
        return { ...result, source: patchWorkspaceDependencies(source) };
      }
      if (url === agentPresetUrl && !restrictedMode) {
        const source = typeof result.source === 'string' ? result.source : Buffer.from(result.source).toString();
        globalThis.__harmonyMinimalPreset = adaptMinimalPreset;
        globalThis.__harmonyBashPipeMark = mark;
        return { ...result, source: replacePinned(source, 'this.config = config;',
          'this.config = globalThis.__harmonyMinimalPreset(config);') };
      }
      if ((url === fileUploadsUrl || url === fileUploadSchemasUrl) && liveshareMobile) {
        const source = typeof result.source === 'string' ? result.source : Buffer.from(result.source).toString();
        const patch = url === fileUploadsUrl ? liveshareMobile.patchFileUploads : liveshareMobile.patchFileUploadSchemas;
        return { ...result, source: patch(source, replacePinned) };
      }
      if (url === liveshareUrl && liveshareMobile) {
        const source = typeof result.source === 'string' ? result.source : Buffer.from(result.source).toString();
        const entry = path.join(dsh, '@deepseek-ai/dsh-experimental-liveshare/lib/owner-gateway/cli.js');
        globalThis.__harmonyLiveshareSpawn = liveshareMobile.createTunnelLauncher(entry, mark);
        globalThis.__harmonyShareViewerUploads = liveshareMobile.addViewerUploads;
        const patched = replacePinned(patchLivesharePolicies(source), 'import { spawn } from "node:child_process";',
          'const spawn = globalThis.__harmonyLiveshareSpawn;');
        return { ...result, source: replacePinned(patched, 'withoutManifestLink(read) : read;',
          'globalThis.__harmonyShareViewerUploads(withoutManifestLink(read)) : read;') };
      }
      if (url === ptcRegistryUrl && !restrictedMode) {
        const source = typeof result.source === 'string' ? result.source : Buffer.from(result.source).toString();
        return { ...result, source: patchSharedPtcExecutor(source) };
      }
      if (url === speechUrl) {
        const source = typeof result.source === 'string' ? result.source : Buffer.from(result.source).toString();
        const supported = replacePinned(source, '"darwin-arm64",', '"openharmony-arm64", "darwin-arm64",');
        const point = 'const handle = this.ctx.subprocess.spawn({';
        const start = supported.indexOf(point);
        const end = supported.indexOf('\n\t\t\ttry {', start);
        if (start < 0 || end < 0 || supported.indexOf(point, start + point.length) >= 0 ||
            !supported.slice(start, end).includes('DSH_SPEECH_TOKEN: token')) {
          throw new Error('Unexpected pinned SenseVoice worker launch');
        }
        let patched = supported.slice(0, start) +
          'const handle = globalThis.__harmonySpeechLaunch(runtime.worker, Object.assign({}, this.config, runtime), this.config.maxLogBytes);' +
          supported.slice(end);
        patched = replacePinned(patched, 'const token = randomBytes(32).toString("hex");', '');
        patched = replacePinned(patched,
          'const worker = {\n\t\t\t\t\thandle,\n\t\t\t\t\turl: `http://127.0.0.1:${await readReady(handle, this.config.maxLogBytes, setup.signal)}`,\n\t\t\t\t\ttoken,',
          'await waitFor(handle.ready, setup.signal);\n\t\t\t\tconst worker = { handle,');
        const request = 'const result = await readTranscript(await fetch(`${worker.url}/transcribe?';
        const send = patched.indexOf(request);
        const settled = patched.indexOf('\n\t\t\t\tcall.signal.throwIfAborted();\n\t\t\t\treturn result;', send);
        if (send < 0 || settled < 0 || patched.indexOf(request, send + 1) >= 0 ||
            !patched.slice(send, settled).includes('body: Buffer.from(input.audio)')) {
          throw new Error('Unexpected pinned SenseVoice request transport');
        }
        return { ...result, source: patched.slice(0, send) + `const reply = await worker.handle.transcribe(input.audio, input.language, call.signal);
          call.signal.throwIfAborted();
          if (!reply.ok) {
            if (reply.invalidInput) throw new SpeechInputError(reply.message);
            throw new Error(reply.message);
          }
          if (Buffer.byteLength(JSON.stringify(reply.value)) > this.config.maxResponseBytes) {
            throw new Error("Speech transcript exceeded its byte limit");
          }
          const result = transcriptSchema.parse(reply.value);` + patched.slice(settled) };
      }
      if (url === creatorUrl) {
        const source = typeof result.source === 'string' ? result.source : Buffer.from(result.source).toString();
        let patched = replacePinned(source, 'Build and export all runtime entry points before reporting ready.',
          'Export all runtime entry points before reporting ready. On HarmonyOS under workspace-write, shell execution may be unavailable. For dependency-free pages, use the shipped browser JavaScript template, write loadable JavaScript without JSX or TypeScript compilation, and read back the manifest, patch and exported modules using file tools. The parent performs installation and live activation checks. Report ready:false if the actual request requires a build or cannot be supported within the current permissions.');
        // A saved removal may require the Host to restart before the old module leaves memory.
        patched = replacePinned(patched, 'phase: result.application === "applied" ? "removed" : previous.phase',
          'phase: (result.application === "applied" || (result.application === "restart-required" && result.changed && !(await this.ctx.pluginManager.listBundles()).some(item => item.name === previous.bundleName && item.installed))) ? "removed" : previous.phase');
        return { ...result, source: patched };
      }
      if (url !== flockUrl && url !== persistenceUrl && url !== subprocessUrl &&
          url !== attachmentUrl && url !== searchUrl && url !== ripgrepUrl && url !== packageUrl &&
          url !== mcpClientUrl && url !== mcpStdioUrl && url !== workflowUrl && url !== compactionUrl &&
          !(ptcEnabled && url === ptcUrl)) return result;
      const source = typeof result.source === 'string' ? result.source : Buffer.from(result.source).toString();
      if (url === ptcUrl) return { ...result, source: patchPtc(source) };
      if (url === workflowUrl) return { ...result, source: patchWorkflow(source) };
      if (url === compactionUrl) return { ...result, source: patchCompaction(source) };
      if (url === mcpClientUrl) {
        return { ...result, source: replacePinned(source, 'env: buildChildEnv(config.env),', 'env: config.env,') };
      }
      if (url === mcpStdioUrl) {
        const isolated = replacePinned(source, '...getDefaultEnvironment(),', '');
        return { ...result, source: replacePinned(isolated, 'import spawn from "cross-spawn";',
          'const spawn = globalThis.__harmonyMcpSpawn;') };
      }
      if (url === subprocessUrl) {
        return { ...result, source: replacePinned(source, 'internals = {};', 'internals = { spawn: globalThis.__harmonyProotSpawn };') };
      }
      if (url === ripgrepUrl) {
        return { ...result, source: replacePinned(source,
          '(await import("@vscode/ripgrep")).rgPath', 'globalThis.__harmonyPackagedRg') };
      }
      if (url === searchUrl) {
        let patched = replacePinned(source, '\t\t"--sort=modified",\n', '');
        patched = replacePinned(patched, 'paths: all', 'paths: await globalThis.__harmonySortGlobPaths(all, run.workdir, exec.signal)');
        if (appGallery) {
          const workdir = '\tconst workdir = exec.agent === void 0 ? process.cwd() : await ctx.workingDirectory.ensure(exec.agent, exec.signal);';
          patched = replacePinned(patched, workdir, workdir +
            '\n\treturn globalThis.__harmonyWorkspaceSearch(workdir, exec.signal, toolName, argv, rawOutputMaxBytes, SearchError);');
        }
        return { ...result, source: patched };
      }
      if (url === packageUrl) {
        if (appGallery) return result;
        let patched = replacePinned(source, 'import { execa } from "execa";',
          'const execa = globalThis.__harmonyPackageRunner;');
        patched = replacePinned(patched, 'this.installedFrom.set(name, used);',
          'this.installedFrom.set(name, used);\n\t\t\t\t\tglobalThis.__harmonyRegistryOrigins.record(this.profile.dir, name, version, used);');
        patched = replacePinned(patched, 'this.installedFrom.delete(name);',
          'this.installedFrom.delete(name);\n\t\t\t\tglobalThis.__harmonyRegistryOrigins.forget(this.profile.dir, name);');
        patched = replacePinned(patched, 'const previousRegistry = this.installedFrom.get(name);',
          'const previousRegistry = this.installedFrom.has(name) ? this.installedFrom.get(name) :\n\t\t\t\tglobalThis.__harmonyRegistryOrigins.read(this.profile.dir, name, from);');
        patched = replacePinned(patched, 'return requested !== void 0 ? requested : this.installedFrom.get(name);',
          'if (requested !== void 0) return requested;\n\t\t\tif (this.installedFrom.has(name)) return this.installedFrom.get(name);\n' +
          '\t\t\tconst version = bundleManifest(name, this.profile.dir, this.profile.installAnchor)?.version;\n' +
          '\t\t\treturn globalThis.__harmonyRegistryOrigins.read(this.profile.dir, name, version);');
        return { ...result, source: patched };
      }
      if (url === attachmentUrl) {
        let patched = replacePinned(source, 'ensureDurableDirectory(home, parse(home).root)',
          'ensureDurableDirectory(home, globalThis.__harmonyAttachmentBoundary(home, parse(home).root))');
        patched = replacePinned(patched, 'createLazyRequire("sharp", import.meta.url)', '() => globalThis.__harmonySharp');
        patched = replacePinned(patched, 'await image.raw().toBuffer();', 'await image.verifyDecoded();');
        patched = replacePinned(patched, 'await link(staged.path, target);',
          "try { await link(staged.path, target); } catch (error) { if (error?.code !== 'EACCES') throw error; globalThis.__harmonyWebRename(staged.path, target); }");
        patched = replacePinned(patched, 'await unlink(staged.path);', 'await removeTemporary(staged.path);');
        patched = replacePinned(patched, 'await link(source, target);',
          "try { await link(source, target); } catch (error) { if (error?.code !== 'EACCES') throw error; await globalThis.__harmonyAttachmentAlias(source, target); }");
        return { ...result, source: patched };
      }
      const point = url === flockUrl ? '    const { platform, arch } = process;' : 'await link(tmp, finalPath);';
      const replacement = url === flockUrl
        ? "    if (process.platform === 'openharmony') return { tryLock: globalThis.__harmonyWebFlock };\n" + point
        : "try { await link(tmp, finalPath); } catch (error) { if (error?.code !== 'EACCES') throw error; globalThis.__harmonyWebRename(tmp, finalPath); }";
      return { ...result, source: replacePinned(source, point, replacement) };
    }
  });
  const exit = process.exit;
  process.exit = function (code) {
    if (booting) throw new Error('DSH requested startup exit ' + code);
    return exit.call(this, code);
  };
  installHostFetch(dsh, require(path.join(root, 'fetch-shim.cjs')));
  const print = console.log.bind(console);
  console.log = (...args) => {
    const text = args[0];
    if (typeof text === 'string' && text.startsWith('dsh web: ' + base + '?token=')) {
      edges = null;
      booting = false;
      mark('web-announced', { loadCount, loadMs: Math.round(loadMs) });
      publish(text.slice('dsh web: '.length)).catch(fail);
      return;
    }
    print(...args);
  };
  const nativePatch = path.join(root, 'tmp/dsh-native.patch.yml');
  const fileSystemOverlay = '- id: fs-sandbox\n  disabled: true\n- insert:\n    - id: harmony-fs\n      name: ' +
    JSON.stringify(path.join(root, 'dsh-harmony-fs.mjs')) + '\n';
  fs.writeFileSync(nativePatch, '- id: workspace-controller\n  config:\n    documentsDirectory: ' + JSON.stringify(workspace) + '\n' +
    (appGallery ? fileSystemOverlay : '') +
    (restrictedMode ? '' : '- id: workspace-dependencies\n  disabled: false\n  config:\n    source: ' + JSON.stringify(root) +
      '\n    root: !!js undefined\n- id: skill-office\n  config:\n    pythonEnvironment: workspace-dependencies\n' +
      '- id: preset-minimal\n  disabled: false\n' +
      '- id: subprocess\n  disabled: true\n- insert:\n    - id: harmony-subprocess\n      name: ' +
      JSON.stringify(path.join(root, 'dsh-harmony-subprocess.mjs')) +
      '\n    - id: harmony-activity\n      name: ' + JSON.stringify(path.join(root, 'dsh-harmony-activity.cjs')) +
      '\n    - id: harmony-environment\n      name: ' + JSON.stringify(path.join(root, 'dsh-harmony-environment.cjs')) +
      '\n' + fileSystemOverlay), { mode: 0o600 });
  const profileName = appGallery
    ? (safeMode ? 'mobile-appgallery-recovery' : 'mobile-appgallery')
    : (safeMode ? 'mobile-recovery' : 'web');
  const patchFiles = [path.join(root, 'dsh-client.patch.yml'), nativePatch];
  if (appGallery) patchFiles.push(appGalleryPatch);
  const args = ['--host', '127.0.0.1', '--port', '19592', '--no-open'];
  const profileArgs = safeMode && !appGallery
    ? ['--profile', profileName, '--from-default-profile', 'web']
    : ['--profile', profileName];
  process.argv = ['node', cli, ...patchFiles.flatMap(file => ['--patch', file]), ...profileArgs, ...args];
  // The CLI's own installation anchor declares only its published dependency
  // closure. Our carrier declares additional official plugins and must supply
  // that manifest through the public application-owned profile API.
  const { initializeProfileFromDefault, prepareProfile, runProfile } = await import(pathToFileURL(path.join(dsh, '@deepseek-ai/dsh/lib/profile-boot.js')).href);
  const { loadLayeredEnv, loadProfile } = await import(appBootUrl);
  mark('cli-imported');
  const installAnchor = path.join(root, '.dsh-0.3.0-rc.1/dsh/package.json');
  let profile;
  if (appGallery) {
    const manifest = path.join(home, 'profiles', profileName, 'package.json');
    if (!fs.existsSync(manifest)) initializeProfileFromDefault(profileName, 'web', home);
    profile = loadProfile('dsh', profileName, installAnchor, home, { userLayer: !safeMode });
  } else if (safeMode) {
    profile = prepareProfile(profileName, true, 'web');
  } else {
    profile = loadProfile('dsh', profileName, installAnchor, home);
    const migration = path.join(profile.dir, '.mobile-harness-default-lsp-v1');
    if (!fs.existsSync(migration)) {
      // LSP payload is large and only needed for code navigation; it is no
      // longer enabled for fresh profiles. Users can enable the shipped bundle
      // from PluginManager after the optional layer has been extracted.
      fs.writeFileSync(migration, '1\n', { mode: 0o600 });
      profile = loadProfile('dsh', profileName, installAnchor, home);
    }
  }
  await runProfile({
    environment: loadLayeredEnv('dsh'), profile: profileName,
    resolvedProfile: { profile, installAnchor },
    patchFiles, args,
  });
  mark('profile-mounted');
}
main().catch(fail);
