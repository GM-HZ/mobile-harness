// Run the ArkTS migration against a real directory tree, including an interrupted upgrade.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const os = require('node:os');
const source = fs.readFileSync(process.argv[2], 'utf8');
const method = source.match(/^  private retirePrivateZod\b[^{]*\{([\s\S]*?)^  }$/m);
assert.ok(method);
const dir = fs.mkdtempSync(os.tmpdir() + '/dsh-upgrade-');
const scope = dir + '/release/dsh/node_modules/@deepseek-ai';
const nested = name => scope + '/' + name + '/node_modules/zod';
const owners = ['dsh-one', 'dsh-two', 'dsh-new', 'dsh-linked', 'dsh-../../invalid'];
const context = { cacheDir: dir, resourceManager: {
  getRawFileContentSync(name) {
    assert.equal(name, 'dsh-zod-owners.json');
    return Buffer.from(JSON.stringify(owners));
  },
} };
let interrupt = true;
const fileIo = {
  accessSync: fs.existsSync, lstatSync: fs.lstatSync,
  readTextSync: file => fs.readFileSync(file, 'utf8'),
  mkdtempSync: prefix => fs.mkdtempSync(prefix.replace(/XXXXXX$/, '')),
  renameSync(from, to) {
    if (interrupt && from === nested('dsh-two')) throw Error('fixture interruption');
    fs.renameSync(from, to);
  },
  async rmdir(path) { fs.rmSync(path, {recursive: true}); },
};
const retire = vm.runInNewContext('(function(context, release) {' + method[1].replace(' as string[]', '') + '})', {
  fileIo, hilog: { warn() {} }, util: {TextDecoder: { create: () => ({decodeToString: bytes => bytes.toString('utf8')}) }},
});
function install(folder, version = '4.6.6') {
  fs.mkdirSync(folder, {recursive: true});
  fs.writeFileSync(folder + '/package.json', JSON.stringify({name: 'zod', version}));
}
try {
  install(scope + '/node_modules/zod');
  install(nested('dsh-one'));
  install(nested('dsh-two'));
  install(nested('dsh-new'), '4.6.7');
  install(nested('dsh-unlisted'));
  install(dir + '/workspace/node_modules/zod');
  fs.symlinkSync(dir + '/workspace', scope + '/dsh-linked');
  retire(context, dir + '/release');
  assert(!fs.existsSync(nested('dsh-one')) && fs.existsSync(nested('dsh-two')));
  interrupt = false;
  retire(context, dir + '/release');
  retire(context, dir + '/release');
  assert(!fs.existsSync(nested('dsh-two')));
  assert(fs.existsSync(nested('dsh-new')) && fs.existsSync(nested('dsh-unlisted')));
  assert(fs.existsSync(scope + '/node_modules/zod/package.json'));
  assert(fs.existsSync(dir + '/workspace/node_modules/zod/package.json'));
} finally {
  fs.rmSync(dir, {recursive: true});
}
