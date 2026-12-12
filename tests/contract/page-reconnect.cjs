// Run the ArkTS recovery handlers with deterministic time and no Host restart API.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(process.argv[2], 'utf8');
const deadlines = new Map();
let id = 0;
const origin = 'http://127.0.0.1:19592';
class WebviewController {}
const page = { controller: new WebviewController(), launchUrl: origin + '/', pageDeadline: -1,
  loginVisible: true, closeLogin() { this.loginVisible = false; } };
const context = vm.createContext({
  LOCAL_ORIGIN: origin, webview: { WebviewController },
  setTimeout(fn, ms) { assert.equal(ms, 30000); deadlines.set(++id, fn); return id; },
  clearTimeout(timer) { deadlines.delete(timer); },
});
for (const method of ['clearPageDeadline', 'watchPage', 'pageFailed', 'retryPage']) {
  const body = source.match(new RegExp('^  private ' + method + '\\(([^)]*)\\): void \\{([\\s\\S]*?)^  }$', 'm'));
  assert.ok(body, method);
  page[method] = vm.runInContext('(function(' + body[1].split(':')[0] + ') {' + body[2] + '})', context);
}
const old = page.controller;
page.watchPage(old);
deadlines.get(page.pageDeadline)();
assert.ok(page.webFailed && !page.splashVisible && !page.loginVisible);
assert.equal(deadlines.size, 0);
for (const invalid of ['https://example.invalid/', origin + '/?token=fixture', '']) {
  page.launchUrl = invalid;
  page.retryPage();
  assert.equal(page.controller, old);
}
page.launchUrl = origin + '/';
page.consentRequired = true;
page.retryPage();
assert.equal(page.controller, old);
page.consentRequired = false;
page.retryPage();
const fresh = page.controller;
assert.notEqual(fresh, old);
assert.ok(!page.webFailed && page.splashVisible);
page.retryPage();
page.pageFailed(old);
assert.equal(page.controller, fresh);
assert.ok(!page.webFailed && deadlines.size === 1);
page.clearPageDeadline();
assert.equal(deadlines.size, 0);
page.pageFailed(fresh);
assert.ok(page.webFailed);

// Run the actual page readiness expression. No page data may cross the bridge.
const check = source.match(/^  private checkPageReady\b[^{]*\{([\s\S]*?)^  }$/m);
assert.ok(check);
const timers = [];
const messages = [];
let reveals = 0;
let extractions = 0;
Object.assign(context, {
  setTimeout(fn, ms) { timers.push({ fn, ms }); },
  hilog: { info(...args) { messages.push(args); } },
  dshEngine: { extractOptional() { extractions++; } },
});
Object.assign(page, {
  webFailed: false, pageDeadline: 42, detachEngine() {},
  finishSplash() { reveals++; },
  getUIContext() { return { getHostContext() { return {}; } }; },
  checkPageReady: vm.runInContext('(function(view) {' + check[1]
    .replace('(value: string)', '(value)').replace(' as common.UIAbilityContext', '') + '})', context),
});
const document = { readyState: 'complete', body: { innerText: 'private' }, title: 'private' };
const location = { origin: 'https://example.invalid' };
fresh.runJavaScript = async code => String(vm.runInNewContext(code, { document, location }));
const tick = () => new Promise(resolve => setImmediate(resolve));
async function next(ms) {
  const timer = timers.shift();
  assert.equal(timer.ms, ms);
  timer.fn();
  await tick();
}
async function verifyReadiness() {
  page.checkPageReady(fresh);
  await tick();
  location.origin = origin;
  document.readyState = 'loading';
  await next(100);
  document.readyState = 'complete';
  document.body.innerText = '  ';
  await next(100);
  assert.equal(reveals, 0);
  document.body.innerText = 'private';
  await next(100);
  assert.equal(reveals, 1);
  assert.equal(page.pageDeadline, -1);
  assert.equal(messages.length, 1);
  assert.ok(!JSON.stringify(messages).includes('private'));
  page.checkPageReady(fresh);
  await next(8000);
  assert.equal(extractions, 1);
  page.pageDeadline = 43;
  page.checkPageReady(fresh);
  page.pageFailed(fresh);
  await tick();
  assert.equal(reveals, 1);
  assert.ok(page.webFailed);
  assert.equal(timers.length, 0);
}
verifyReadiness().catch(error => { console.error(error); process.exitCode = 1; });

// The initial blank document may finish before or after the authenticated URL is ready.
const prepared = source.match(/^  private loadPreparedPage\b[^{]*\{([\s\S]*?)^  }$/m);
assert.ok(prepared, 'wait for both the blank renderer and a confirmed session');
const load = vm.runInNewContext('(function(view) {' + prepared[1] + '})');
for (const blankFirst of [true, false]) {
  const loads = [];
  const controller = { loadUrl(url) { loads.push(url); } };
  const state = { controller, detachEngine() {}, pageDeadline: blankFirst ? -1 : 9,
    preparedView: blankFirst ? controller : undefined, launchUrl: blankFirst ? '' : origin + '/' };
  load.call(state, controller);
  assert.deepEqual(loads, []);
  Object.assign(state, { preparedView: controller, launchUrl: origin + '/', pageDeadline: 9 });
  for (const blocked of [{ webFailed: true }, { consentRequired: true }, { controller: old },
    { detachEngine: undefined }, { pageDeadline: -1 }, { preparedView: old }]) {
    load.call({ ...state, ...blocked }, controller);
  }
  assert.deepEqual(loads, []);
  load.call(state, controller);
  state.preparedView = controller; // a duplicate about:blank event must not replay the navigation
  load.call(state, controller);
  assert.deepEqual(loads, [origin + '/']);
}
