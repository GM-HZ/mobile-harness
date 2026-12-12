"""Exercise the self bundle with real registry downloads and two code navigation requests."""
import argparse
import json
from pathlib import Path
import re
import runpy
import subprocess
import time
import uuid

here = Path(__file__).parent
probe = runpy.run_path(str(here / 'mate60-proot-exec.py'))
lab = runpy.run_path(str(here.parents[1] / 'scripts/adaptation/device_lab.py'))
NAME = '@mobile-harness/lsp'
ROOT = 'alpine/.dsh-0.2.2-rc.5/'
PORT = ('tcp:19687', 'tcp:19592')


def enabled(device):
    bundle, = [row for row in device.rpc('pluginManager/listBundles', {}) if row['name'] == NAME]
    assert bundle['availability'] == 'installation' and not bundle.get('error')
    return bundle['enabled']


def activate(device, value, evidence):
    result = device.rpc('pluginManager/setBundleEnabled', {'name': NAME, 'enabled': value}, timeout=150)
    if result.get('application') not in ('applied', 'restart-required'):
        diagnostic = str(result.get('error', {}).get('diagnostic', ''))
        evidence['activationError'] = next((key for key in (
            'SubprocessExecutableNotFoundError', 'LSP download unavailable', 'LSP integrity check failed',
            'ENOSPC', 'ETIMEDOUT', 'ECONNRESET', 'ENOTFOUND', 'timeout') if key in diagnostic), 'unknown')
        raise RuntimeError('bundle-change-failed')
    assert enabled(device) == value


def restart(device):
    assert not any(x['running'] for x in device.rpc('session/list', {'_request': {}})['items'])
    device.hdc('shell', 'aa force-stop ' + lab['BUNDLE'])
    time.sleep(1)
    device.hdc('shell', 'aa start -a EntryAbility -b ' + lab['BUNDLE'])
    assert device.ready(timeout=120)


def navigate(device, default, evidence):
    folder = 'alpine/workspace-native/lsp-' + uuid.uuid4().hex
    owner = folder + '/.owner-' + uuid.uuid4().hex
    workspace = session = None
    assert device.app(f'mkdir {folder} && touch {owner} && printf OK') == 'OK'
    try:
        for name, content in {
            'shapes.py': 'def diameter(radius: float) -> float:\n    return radius * 2\n',
            'main.py': 'from shapes import diameter\narea = diameter(4.0)\n',
            'tsconfig.json': json.dumps({'compilerOptions': {'module': 'nodenext', 'target': 'es2022',
                                                              'strict': True, 'types': [], 'skipLibCheck': True}}),
            'shapes.ts': 'export function twice(x: number) { return x * 2; }\n',
            'main.ts': "import { twice } from './shapes.js';\nconst answer = twice(9);\n",
        }.items():
            probe['upload_file'](device, folder + '/' + name, content.encode())
        created = device.rpc('workspace/create', {'request': {'path': probe['FILES'] + '/' + folder}})
        assert created['created']
        workspace = created['workspace']['workspaceId']
        session = device.rpc('session/create', {'request': {'workspaceId': workspace}})['sessionId']
        probe['select_default_model'](device, session, default)
        for ext, column, expected in [('py', 9, 'shapes.py:1:5'), ('ts', 17, 'shapes.ts:1:17')]:
            evidence['stage'] = 'definition-' + ext
            args = {'operation': 'goToDefinition', 'file_path': 'main.' + ext, 'line': 2, 'character': column}
            instruction = 'Call lsp exactly once with ' + json.dumps(args) + '. No other tools. Report the result.'
            calls, results, _ = probe['prompt'](device, session, instruction, timeout=140)
            evidence['toolCalls'][ext] = [call['name'] for call in calls]
            assert len(calls) == 1 and calls[0]['name'] == 'lsp' and json.loads(calls[0]['arguments']) == args
            assert len(results) == 1 and not results[0]['isError']
            assert probe['texts'](results).strip() == expected
            evidence['definitions'][ext] = expected
    finally:
        if session:
            archived = device.rpc('workspace/archiveSession', {'request': {'sessionId': session, 'stopActivity': True}})
            assert session in archived['archivedSessionIds']
        if workspace:
            assert device.rpc('workspace/delete', {'request': {'workspaceId': workspace}})['deleted']
        assert device.app(f'test -f {owner} && test ! -L {folder} && rm -rf {folder} && printf OK') == 'OK'
        evidence['fixtureCleanupOk'] = True


def run(device, evidence):
    assert lab['detect'](device.target) and device.hdc('shell', 'param get const.product.model') == 'BRA-AL00'
    assert device.self_build() and PORT[0] not in device.hdc('fport', 'ls')
    evidence['versionCode'] = lab['status'](device.target)['versionCode']
    assert 'Forwardport result:OK' in device.hdc('fport', *PORT)
    try:
        assert device.ready(timeout=120)
        catalog = device.rpc('session/modelCatalog', {})
        default = catalog['default']
        assert default['provider'] == 'deepseek-account' and catalog['routableProviders'] == ['deepseek-account']
        assert not any(x['running'] for x in device.rpc('session/list', {'_request': {}})['items'])
        locked = json.loads(device.app('cat ' + ROOT + 'dsh/node_modules/@mobile-harness/lsp/delivery.json'))
        assert re.fullmatch('lsp-[0-9a-f]{20}', locked['directory'])
        directory = ROOT + 'toolchains/' + locked['directory']
        def identity():
            return device.app('test -d ' + directory + ' && stat -c %i ' + directory + ' || printf absent')
        initial = enabled(device)
        evidence.update(initialEnabled=initial, initialCache=identity() != 'absent', delivery=locked['directory'])
        try:
            evidence['stage'] = 'enable'
            start = time.monotonic()
            activate(device, True, evidence)
            evidence['enableMs'] = round((time.monotonic() - start) * 1000)
            installed = identity()
            assert installed.isdigit()
            versions = {}
            for package in ('typescript', 'typescript-language-server', 'pyright'):
                path = directory + '/node_modules/' + package + '/package.json'
                versions[package] = json.loads(device.app('cat ' + path))['version']
            evidence['versions'] = versions
            pins = json.loads((here.parents[1] / 'runtime/harmonyos/dsh/lsp-sources.json').read_text())
            assert versions == {name: row['version'] for name, row in pins.items()}
            evidence['stage'] = 'restart'
            restart(device)
            assert enabled(device) and identity() == installed
            assert any(row['moduleName'] == '@deepseek-ai/dsh-lsp-stdio' and row['enabled'] and
                       row.get('fiberPhase') is not None for row in device.rpc('pluginManager/listPlugins', {}))
            navigate(device, default, evidence)
            evidence['stage'] = 'reuse'
            activate(device, False, evidence)
            restart(device)
            assert not enabled(device)
            start = time.monotonic()
            activate(device, True, evidence)
            evidence['reuseMs'] = round((time.monotonic() - start) * 1000)
            assert identity() == installed
            evidence['sameInstallReused'] = True
        finally:
            if enabled(device) != initial:
                activate(device, initial, evidence)
                restart(device)
            evidence['restored'] = enabled(device) == initial
            assert evidence['restored'] and lab['status'](device.target)['versionCode'] == evidence['versionCode']
    finally:
        device.hdc('fport', 'rm', *PORT)
    evidence.update(stage='complete', ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    evidence = dict(stage='preflight', ok=False, definitions={}, toolCalls={},
                    commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip())
    try:
        run(probe['Device'](args.target, 19687), evidence)
    except probe['ProbeTurnError'] as error:
        evidence['turnFailure'] = error.details
    except Exception as error:
        evidence['error'] = type(error).__name__
        trace = error.__traceback__
        while trace.tb_next:
            trace = trace.tb_next
        evidence['line'] = trace.tb_lineno
    args.output.write_text(json.dumps(evidence, indent=2) + '\n')
    print(json.dumps(evidence))
    raise SystemExit(0 if evidence['ok'] else 1)
