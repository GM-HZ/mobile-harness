# Run only inside the disposable project owned by the test.
set -eu
git init -q origin
printf 'committed\n' > origin/source
git -C origin add source
git -C origin -c user.name=mobile -c user.email=mobile@example.invalid -c commit.gpgsign=false commit -qm check
git clone -q --local --no-hardlinks origin clone
test "$(cat clone/source)" = committed
test "$(git -C clone rev-parse HEAD)" = "$(git -C origin rev-parse HEAD)"
echo GIT_CLONE_OK

mkdir package
printf '%s\n' '{"name":"mh-local-lib","version":"1.0.0","main":"index.cjs","scripts":{"preinstall":"echo WRONG > unexpected"}}' > package/package.json
echo 'module.exports=42' > package/index.cjs
python3 -c 'import tarfile; f=tarfile.open("local.tgz","w:gz"); f.add("package"); f.close()'
printf '%s\n' '{"name":"project","version":"1.0.0","private":true,"scripts":{"postinstall":"echo ERROR > unwanted"},"dependencies":{"mh-local-lib":"file:./local.tgz"}}' > package.json
pnpm install --offline --store-dir=./store > pnpm.log 2>&1 || { tail -8 pnpm.log; exit 1; }
test ! -L node_modules/mh-local-lib
test ! -f unwanted
test ! -f node_modules/mh-local-lib/unexpected
node -e 'require("node:assert/strict").equal(require("mh-local-lib"), 42)'
echo PNPM_IMPORT_OK

echo 'const value: string = "ok";' > good.ts
echo 'const value: string = 1;' > bad.ts
if tsc --version > version.log 2>&1; then
    tsc --noEmit --target es2022 good.ts
    if tsc --noEmit --target es2022 bad.ts > diagnostics.log 2>&1; then exit 1; fi
    grep -q TS2322 diagnostics.log
    echo TSC_DIAGNOSTIC_OK
else
    test "$?" = 127
    grep -q 'project root' version.log
    echo TSC_NOT_INSTALLED
fi

node - <<'JS'
const assert = require('node:assert/strict');
const m = process.memoryUsage();
assert.ok(m.heapTotal >= m.heapUsed && m.heapUsed > 0 && m.external >= 0);
if (m.rss === null) {
  assert.equal(m.arrayBuffers, null);
  assert.throws(() => process.memoryUsage.rss(), e =>
    e.syscall === 'uv_resident_set_memory' && ['ENOENT', 'EACCES', 'EPERM'].includes(e.code));
  console.log('MEMORY_SOURCE=v8');
} else {
  assert.ok(m.rss > 0 && m.arrayBuffers >= 0);
  console.log('MEMORY_SOURCE=native');
}
console.log('MEMORY_HEAP_OK');
JS

echo 'require("node:fs").writeFileSync("test.context",process.env.NODE_TEST_CONTEXT || "none");require("node:test")("local",()=>require("node:assert/strict").equal(require("mh-local-lib"),42))' > project.test.cjs
node -e 'const p=require("node:child_process").spawnSync("/bin/node",["-p","40+2"],{encoding:"utf8",timeout:5000}); console.log("SPAWN="+(p.error?.code || (p.status===0 && p.stdout.trim()==="42" ? "OK" : "FAILED")))'
node - <<'JS'
const { spawn } = require('node:child_process');
const child = spawn('/bin/node', ['-e', 'console.log("OUT");console.error("ERR");process.exitCode=37'], { timeout: 10000 });
let out = '', err = '', failure;
child.stdout?.on('data', b => { out += b; });
child.stderr?.on('data', b => { err += b; });
child.on('error', e => { failure = e.code; });
child.on('close', code => {
  const match = code === 37 && out.trim() === 'OUT' && err.trim().split('\n').includes('ERR');
  console.log('ASYNC_SPAWN=' + (failure || (match ? 'OK' : 'FAILED')));
});
JS
if node --test project.test.cjs > test.log 2>&1; then
  grep -q 'pass 1' test.log
  grep -qx 'child-v8' test.context
  echo NODE_DEFAULT_OK
else
  echo "NODE_DEFAULT_EXIT=$?"
fi
node --test --test-isolation=none project.test.cjs > single.log 2>&1
grep -q 'pass 1' single.log
echo NODE_SINGLE_OK
