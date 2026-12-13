// Drive the actual converter with delayed RPC replies and a manual clock.
'use strict';
const assert = require('node:assert/strict');
const {EventEmitter} = require('node:events');
const {PassThrough} = require('node:stream');
const {mock} = require('node:test');
const { createOfficeFactory } = require(process.argv[2] || '../../packages/dsh-host/dsh-harmony-office.cjs');

async function test() {
  const actions = [], pending = [], closing = [];
  const flush = () => new Promise(resolve => setImmediate(resolve));
  const start = () => {
    actions.push('start');
    const child = Object.assign(new EventEmitter(), {
      runtime: 'native', stdout: new PassThrough(), stderr: new PassThrough(), stdin: new PassThrough(),
    });
    child.stdin.on('data', data => {
      const { id, method } = JSON.parse(data);
      const reply = () => child.stdout.write('MH_OFFICE_RPC ' + JSON.stringify({id, value:method}) + '\n');
      if (method === 'initialize') reply();
      else if (method === 'dispose') {
        actions.push('dispose');
        closing.push(() => {
          reply();
          child.emit('exit', 0);
          child.emit('close');
        });
      } else pending.push(reply);
    });
    return child;
  };
  mock.timers.enable({apis:['setTimeout']});
  try {
    const factory = createOfficeFactory('/home', start, () => {}, '');
    const converter = await factory.createConverter();
    const input = { inputPath: '/home/in', outputPath: '/home/out' };
    const first = converter.convert(input);
    const second = converter.render(input);
    await flush();
    pending.shift()();
    assert.equal(await first, 'convert');
    mock.timers.tick(16000);
    assert.deepEqual(actions, ['start']);
    pending.shift()();
    assert.equal(await second, 'render');
    mock.timers.tick(14000);
    const hot = converter.recalculate(input);
    await flush();
    pending.shift()();
    assert.equal(await hot, 'recalculate');
    mock.timers.tick(14999);
    assert.deepEqual(actions, ['start']);
    mock.timers.tick(1);
    assert.deepEqual(actions, ['start','dispose']);
    const pair = Promise.all([converter.render(input),converter.convert(input)]);
    await flush();
    assert.equal(actions.length, 2);
    closing.shift()();
    await flush();
    assert.deepEqual(actions, ['start','dispose','start']);
    pending.splice(0).forEach(reply => reply());
    assert.deepEqual(await pair, ['render','convert']);
    const done = converter.dispose();
    await flush();
    closing.shift()();
    await done;
    mock.timers.tick(60000);
    assert.deepEqual(actions, ['start','dispose','start','dispose']);
    await assert.rejects(converter.render(input), { code:'unavailable' });
  } finally {
    mock.timers.reset();
  }
}
test().then(() => console.log('Office idle contract passed')).catch(error => { console.error(error); process.exitCode = 1; });
