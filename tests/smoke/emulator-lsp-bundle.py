"""Built-in LSP ownership, disable persistence, and enablement through PluginManager."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import re
import time
import tempfile
import uuid

agent = runpy.run_path(str(Path(__file__).with_name('emulator-agent-continuation.py')))
support = agent['support']
PROFILE = 'alpine/native-benchmark-home/profiles/web'
NAME = '@mobile-harness/lsp'


def bundle(emulator):
    found = [item for item in emulator.rpc('pluginManager/listBundles', {}) if item['name'] == NAME]
    assert len(found) == 1, found
    item = found[0]
    assert item['availability'] == 'installation' and not item['removable'] and not item.get('error'), item
    return {key: item[key] for key in ['name', 'availability', 'removable', 'enabled', 'version']}


def wait_optional_payload(emulator):
    """The optional layer is extracted after first reveal; wait before enabling LSP."""
    for _ in range(120):
        # Emulator.app already starts in the application's files directory.
        identity = emulator.app(
            "cd alpine/.dsh-0.2.2-rc.5 && "
            "test -s toolchains/lsp/node_modules/typescript/lib/tsserver.js && "
            "test -s dsh/node_modules/pyright/langserver.index.js && "
            "cat .validated-unpack-v2-dsh-layer-optional.zip 2>/dev/null")
        if re.fullmatch(r"[0-9a-f]{64}", identity):
            return identity
        time.sleep(1)
    raise AssertionError("optional LSP payload did not become available")


def run(emulator, output):
    evidence = {}; suffix = '.mh-lsp-toggle-' + uuid.uuid4().hex[:8]
    saved = {}; before = {}; initial = None
    try:
        emulator.ready('normal')
        for path in [PROFILE + '/package.json', PROFILE + '/pnpm-lock.yaml', 'mobile-harness-boot.json']:
            exists = emulator.app('test -e ' + path + ' && printf PRESENT') == 'PRESENT'
            if exists:
                saved[path] = agent['read_bytes'](emulator, path)
                if path.endswith('.json'): json.loads(saved[path])
                before[path] = hashlib.sha256(saved[path]).hexdigest()
        assert PROFILE + '/package.json' in saved and 'mobile-harness-boot.json' in saved
        evidence['optionalLayer'] = wait_optional_payload(emulator)
        # Fresh profiles no longer enable LSP by default: it is a large optional
        # payload for code navigation. Enable it first, then exercise the toggle.
        initial = bundle(emulator)
        if not initial['enabled']:
            evidence['initialEnable'] = emulator.rpc('pluginManager/setBundleEnabled',
                                                     {'name': NAME, 'enabled': True})
            assert evidence['initialEnable']['application'] in ['applied', 'restart-required'], evidence['initialEnable']
            emulator.stop(); emulator.start(); evidence['initialReadyMs'] = emulator.ready('normal')
        evidence['before'] = bundle(emulator); assert evidence['before']['enabled']
        evidence['disable'] = emulator.rpc('pluginManager/setBundleEnabled', {'name': NAME, 'enabled': False})
        assert evidence['disable']['application'] in ['applied', 'restart-required'], evidence['disable']
        emulator.stop(); emulator.start(); evidence['disabledRestartReadyMs'] = emulator.ready('normal')
        evidence['afterDisabledRestart'] = bundle(emulator); assert not evidence['afterDisabledRestart']['enabled']
        active = [row for row in emulator.rpc('pluginManager/listPlugins', {})
                  if row['moduleName'] in ['@deepseek-ai/dsh-lsp', '@deepseek-ai/dsh-lsp-stdio', '@deepseek-ai/dsh-tool-lsp']
                  and row.get('enabled')]
        assert not active, active
        evidence['defaultMigrationDidNotReenable'] = True
        evidence['enable'] = emulator.rpc('pluginManager/setBundleEnabled', {'name': NAME, 'enabled': True})
        assert evidence['enable']['application'] in ['applied', 'restart-required'], evidence['enable']
        emulator.stop(); emulator.start(); evidence['enabledRestartReadyMs'] = emulator.ready('normal')
        evidence['afterEnabledRestart'] = bundle(emulator); assert evidence['afterEnabledRestart']['enabled']
        active = [row for row in emulator.rpc('pluginManager/listPlugins', {})
                  if row['moduleName'] == '@deepseek-ai/dsh-lsp-stdio' and row.get('enabled')]
        assert len(active) == 1 and active[0].get('fiberPhase') is not None, active
        evidence['officialProviderActive'] = True
    finally:
        try:
            if initial is not None:
                emulator.stop()
                # Keep the verified original bytes outside the changing profile.
                # Verify restoration before starting Host, preserving the first
                # test failure rather than replacing it with a readiness error.
                with tempfile.TemporaryDirectory() as temporary:
                    for index, (path, body) in enumerate(saved.items()):
                        local = Path(temporary) / str(index); local.write_bytes(body)
                        remote = '/data/local/tmp/' + suffix + '-' + str(index)
                        try:
                            assert 'FileTransfer finish' in emulator.hdc('file', 'send', str(local), remote)
                            emulator.app('cp ' + remote + ' ' + path)
                            assert agent['read_bytes'](emulator, path) == body, path
                        finally: emulator.hdc('shell', 'rm', '-f', remote)
                lock = PROFILE + '/pnpm-lock.yaml'
                if lock not in saved:
                    emulator.app('rm -f ' + lock)
                emulator.start(); evidence['restoredReadyMs'] = emulator.ready('normal')
                after = {path: hashlib.sha256(agent['read_bytes'](emulator, path)).hexdigest() for path in saved}
                assert before == after, (before, after)
                assert bundle(emulator)['enabled'] == initial['enabled']
                evidence['configurationHashesRestored'] = after
        finally: output.write_text(json.dumps(evidence, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target'); parser.add_argument('output', type=Path); options = parser.parse_args()
    emulator = support['Emulator'](options.target, 19643); forward = ('tcp:19643', 'tcp:19592')
    emulator.hdc('fport', *forward)
    try: run(emulator, options.output)
    finally: emulator.hdc('fport', 'rm', *forward)
