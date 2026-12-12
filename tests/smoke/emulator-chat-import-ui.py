"""Open the official import dialog in the actual HarmonyOS ArkWeb client."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import time
import uuid

flow = runpy.run_path(str(Path(__file__).with_name('emulator-chat-import.py')))
support = flow['support']
APP_ID = 'org.sayact.nodepoc'
IMPORT_LABELS = {'导入 DeepSeek 会话', 'Import DeepSeek chats'}
TITLE_LABELS = {'导入 DeepSeek 会话记录', 'Import DeepSeek chat history'}


def controls(emulator, bundle=APP_ID):
    remote = '/data/local/tmp/mh-import-layout-' + uuid.uuid4().hex + '.json'
    try:
        window = ['-b', bundle] if bundle else []
        emulator.hdc('shell', 'uitest', 'dumpLayout', *window, '-p', remote)
        document = json.loads(emulator.hdc('shell', 'cat', remote))
    finally:
        emulator.hdc('shell', 'rm', '-f', remote)
    stack = [document]
    rows = []
    while stack:
        node = stack.pop()
        stack.extend(node.get('children', []))
        item = node.get('attributes', {})
        rows.append({key: item.get(key, '') for key in ['type', 'text', 'description', 'bounds']})
    return rows


def find(rows, labels, kind=None):
    return next((row for row in rows if (kind is None or row['type'] == kind)
                 and (row['text'] in labels or row['description'] in labels)), None)


def wait_control(emulator, labels, kind=None):
    until = time.monotonic() + 12
    last_row = None
    while time.monotonic() < until:
        rows = controls(emulator)
        row = find(rows, labels, kind)
        if row and row == last_row:
            return row
        last_row = row
        time.sleep(.2)
    visible = [row for row in rows if row['type'] in {'dialog', 'heading'} or
               'DeepSeek' in row['text'] or row['text'] in {'导出文件', 'Export file'}]
    raise AssertionError(f'No {kind or "control"} with label {labels} in the actual UI: {visible}')


def tap(emulator, row):
    left, top, right, bottom = map(int, re.findall(r'\d+', row['bounds']))
    assert right > left and bottom > top, row
    return emulator.hdc('shell', 'uitest', 'uiInput', 'click', str((left+right)//2), str((top+bottom)//2))


def open_sidebar(emulator):
    deadline = time.monotonic() + 20
    previous = None
    retry_at = 0
    rows = []
    while time.monotonic() < deadline:
        rows = controls(emulator)
        new_session = None
        if find(rows, {'预览版说明', 'Preview Notice'}, 'dialog'):
            control = find(rows, {'继续', 'Continue'}, 'button')
        elif find(rows, {'开始使用', 'Get started'}, 'dialog'):
            control = find(rows, {'关闭', 'Close'}, 'button')
        else:
            new_session = find(rows, {'新建会话', 'New session', '新建聊天', 'New chat'}, 'button')
            control = new_session or find(rows, {'打开侧边栏', 'Open sidebar'}, 'button')
        if control != previous:
            retry_at = 0
        elif control is not None:
            if new_session is not None:
                return
            if time.monotonic() >= retry_at:
                tap(emulator, control)
                retry_at = time.monotonic() + 1
        previous = control
        time.sleep(.2)
    types = sorted({row['type'] for row in rows if row['type']})
    raise AssertionError(f'New Session button did not appear after opening the sidebar ({len(rows)} UI nodes, types {types})')


def run(emulator, output):
    evidence = {}
    originals = {}
    nonce = '/data/local/tmp/mh-import-ui-' + uuid.uuid4().hex
    try:
        emulator.ready('normal')
        originals = {path: flow['read_config'](emulator, path) for path in [
            flow['PROFILE']+'/package.json', flow['PROFILE']+'/pnpm-lock.yaml', 'mobile-harness-boot.json',
        ]}
        flow['bundle'](emulator, False)
        # Verify the import action in a configured client. The first-use
        # credential dialog can appear after the sidebar already opened and
        # intercept a tap on an otherwise visible underlying control.
        with support['model_key'](emulator):
            evidence['enabledReadyMs'] = flow['switch'](emulator, True)
            open_sidebar(emulator)
            evidence['importButton'] = wait_control(emulator, IMPORT_LABELS, 'button')
            evidence['importButtonTap'] = tap(emulator, evidence['importButton'])
            evidence['importDialogTitle'] = wait_control(emulator, TITLE_LABELS, 'dialog')
            evidence['exportFileControl'] = wait_control(emulator, {'导出文件', 'Export file'})
            evidence['disabledReadyMs'] = flow['switch'](emulator, False)
            open_sidebar(emulator)
            assert find(controls(emulator), IMPORT_LABELS, 'button') is None
            evidence['buttonRemovedAfterDisable'] = True
        evidence['testCredentialRemoved'] = True
    finally:
        try:
            if originals:
                emulator.stop()
                for i, (path, body) in enumerate(originals.items()):
                    flow['restore_config'](emulator, path, body, nonce+str(i))
                emulator.start()
                evidence['restoredReadyMs'] = emulator.ready('normal')
                after = {path: flow['read_config'](emulator, path) for path in originals}
                assert after == originals
                evidence['restoredConfigurationHashes'] = {
                    path: hashlib.sha256(body).hexdigest() if body is not None else None for path, body in after.items()
                }
        finally:
            output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if not os.environ.get('MH_TEST_DEEPSEEK_API_KEY'):
        parser.error('MH_TEST_DEEPSEEK_API_KEY is required for the configured-client fixture')
    emulator = support['Emulator'](args.target, 19643)
    forward = ('tcp:19643', 'tcp:19592')
    emulator.hdc('fport', *forward)
    try:
        run(emulator, args.output)
    finally:
        emulator.hdc('fport', 'rm', *forward)
