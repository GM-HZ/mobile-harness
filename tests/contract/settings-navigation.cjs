'use strict';
// Run the packaged rows with the imports provided by the pinned General module.
// Registration alone won't catch stale references inside lazy React components.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.resolve(process.argv[2], 'node_modules/@deepseek-ai');
const read = name => fs.readFileSync(path.join(root, 'dsh-client-ui-' + name, 'lib/client.js'), 'utf8');
const source = read('settings-general');
assert.match(read('primitives'), /exports\.Button=/);
const button = Symbol('Button');
const jsx = (type, props) => ({ type, props });
const imports = {
  '@deepseek-ai/dsh-client-ui-primitives/client': { Button: button },
  'react/jsx-runtime': { jsx, jsxs: jsx },
};
const rows = new Map();
const jumps = [];
const scope = {
  document: { documentElement: { lang: 'zh' } },
  window: { location: { assign: url => jumps.push(url) } },
  require: name => imports[name],
  ctx: { slots: {
    inject: (name, setup) => { assert.equal(name, 'settings.general.item'); setup(); },
    register: ({ id, name }, render) => {
      assert.equal(name, 'settings.general.item');
      assert.ok(!rows.has(id));
      rows.set(id, render);
    },
  } },
};
const begin = source.indexOf('function MobileHarnessNavigationRow(');
const end = source.indexOf('function apply(ctx){registerMobileHarnessRecovery(ctx);', begin);
assert.ok(begin >= 0 && end > begin);
const bindings = [...source.matchAll(/(?:let|var|const) \w+=require\("([^"]+)"\);/g)]
  .filter(m => Object.hasOwn(imports, m[1])).map(m => m[0]).join('\n');
const css = source.match(/var DeveloperToolsRow_module_css_default=\{[^}]+\}/);
assert.ok(css);
vm.runInNewContext([bindings, css[0], 'const NS = "general"', source.slice(begin, end),
  'registerMobileHarnessRecovery(ctx)'].join(';\n'), scope);
assert.equal(rows.size, 3);
for (const id of ['github', 'recovery', 'notices']) {
  const render = rows.get('mobile-harness-' + id);
  for (const lang of ['zh-CN', 'en']) {
    scope.document.documentElement.lang = lang;
    const action = render().props.children.at(-1);
    assert.equal(action.type, button);
    assert.ok(action.props.children);
    action.props.onClick();
    assert.deepEqual(jumps.splice(0), ['/.mobile-harness/' + id]);
  }
}
console.log('Mobile settings navigation renders and dispatches all three routes');
