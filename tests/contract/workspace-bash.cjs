// Exercise the assembled executor's preparation boundary without starting a process.
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const source = fs.readFileSync(0, 'utf8').replace(/^import .*;$/gm, '').replace(/^export .*;$/gm, '');
class SandboxUnavailableError extends Error {}
const Executor = vm.runInNewContext(source + '\nSandboxBashExecutor', {
  SandboxUnavailableError, LocalBashExecutor: class {},
});

(async () => {
  const policy = { mode: 'workspace-write', workspaceRoot: '/workspace' };
  const signal = new AbortController().signal;
  const prepared = { argv: ['confined'] };
  const run = (mode, confine, abort = signal) => Executor.prototype.confine.call(
    { ctx: { sandbox: { confine } } }, 'node test.cjs', mode, abort);
  assert.equal(await run(policy, (argv, received, cancellation) => {
    assert.deepEqual([...argv], ['/bin/bash', '-c', 'node test.cjs']);
    assert.equal(received, policy);
    assert.equal(cancellation, signal);
    return prepared;
  }), prepared);
  for (const [mode, error, cancel, hint] of [
    [policy, new SandboxUnavailableError('desktop'), signal, true],
    [{ mode: 'read-only' }, new SandboxUnavailableError('desktop'), signal, false],
    [policy, new Error('denied'), signal, false],
    [policy, new SandboxUnavailableError('desktop'), AbortSignal.abort(), false],
  ]) {
    const original = error.message;
    let calls = 0;
    await assert.rejects(run(mode, async () => { calls++; throw error; }, cancel), actual => {
      assert.equal(actual, error);
      if (hint) {
        assert.match(actual.message, /命令未执行.*一次授权.*不限于工作区.*sandbox_permissions.*justification/);
        assert.doesNotMatch(actual.message, /\/permission/);
      } else assert.equal(actual.message, original);
      return true;
    });
    assert.equal(calls, 1);
    assert.notEqual(mode.mode, 'danger-full-access');
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
