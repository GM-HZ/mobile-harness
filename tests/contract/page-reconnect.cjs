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
