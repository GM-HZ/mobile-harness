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
HISTORY_LABELS = {'导入 DeepSeek 历史会话', 'Import DeepSeek chats'}
WELCOME = {'接着聊以前的对话', 'Continue your conversations'}
ACCOUNT = {'开始使用', 'Get started'}
PREVIEW = {'预览版说明', 'Preview Notice'}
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
        if find(rows, PREVIEW, 'dialog'):
            control = find(rows, {'继续', 'Continue'}, 'button')
        elif find(rows, ACCOUNT, 'dialog'):
            control = find(rows, {'关闭', 'Close'}, 'button')
        elif find(rows, WELCOME, 'dialog'):
            control = find(rows, {'跳过', 'Skip'}, 'button')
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


def general(emulator):
    return next(row for row in emulator.rpc('settings/describe', {})['namespaces']
                if row['ns'] == 'ui-settings-general')


def set_onboarding(emulator, flags):
    current = general(emulator)
    section = current.get('user', {}).copy()
    for key in ('welcomeNoticeVersion', 'historyImportSeen'):
        section.pop(key, None)
        if key in flags:
            section[key] = flags[key]
    emulator.rpc('settings/replace', {'ns': current['ns'], 'section': section,
                                      'expectedRevision': current['revision']})


def first_run(emulator, evidence):
    set_onboarding(emulator, {})
    emulator.stop()
    emulator.start()
    emulator.ready('normal')
    evidence['order'] = []
    for title, action in [(PREVIEW, {'继续', 'Continue'}), (ACCOUNT, {'关闭', 'Close'}),
                          (WELCOME, {'跳过', 'Skip'})]:
        dialog = wait_control(emulator, title, 'dialog')
        rows = controls(emulator)
        evidence['order'].append(dialog['text'])
        if title == WELCOME:
            assert dialog['bounds'] == next(r['bounds'] for r in rows if r['type'] == 'Web')
            assert find(rows, HISTORY_LABELS, 'button')
        else:
            assert not find(rows, HISTORY_LABELS)
        tap(emulator, wait_control(emulator, action, 'button'))
    wait_control(emulator, {'打开侧边栏', 'Open sidebar'}, 'button')
    assert not find(controls(emulator), WELCOME | HISTORY_LABELS)
    assert general(emulator)['user']['historyImportSeen'] is True
    flow['bundle'](emulator, False)
    emulator.stop()
    emulator.start()
    emulator.ready('normal')
    wait_control(emulator, ACCOUNT, 'dialog')
    tap(emulator, wait_control(emulator, {'关闭', 'Close'}, 'button'))
    wait_control(emulator, {'打开侧边栏', 'Open sidebar'}, 'button')
    assert general(emulator)['user']['historyImportSeen'] is True
    assert not find(controls(emulator), WELCOME | HISTORY_LABELS)
    evidence['skipSurvivedRestart'] = True


def settings_import(emulator, evidence):
    open_sidebar(emulator)
    assert not find(controls(emulator), IMPORT_LABELS | HISTORY_LABELS)
    for labels in [{'账号菜单', 'Account menu'}, {'设置', 'Settings'}, {'通用设置', 'General'}]:
        tap(emulator, wait_control(emulator, labels))
    wait_control(emulator, HISTORY_LABELS)
    evidence['importButton'] = wait_control(emulator, {'导入', 'Import'}, 'button')
    tap(emulator, evidence['importButton'])
    evidence['importDialogTitle'] = wait_control(emulator, TITLE_LABELS, 'dialog')
    evidence['exportFileControl'] = wait_control(emulator, {'导出文件', 'Export file'})
    flow['bundle'](emulator, True)


def run(emulator, output, *, onboarding=False):
    evidence = {}
    originals = {}
    flags = None
    nonce = '/data/local/tmp/mh-import-ui-' + uuid.uuid4().hex
    try:
        emulator.ready('normal')
        originals = {path: flow['read_config'](emulator, path) for path in [
            flow['PROFILE']+'/package.json', flow['PROFILE']+'/pnpm-lock.yaml', 'mobile-harness-boot.json',
        ]}
        flow['bundle'](emulator, False)
        flags = general(emulator).get('user', {})
        if onboarding:
            first_run(emulator, evidence)
            settings_import(emulator, evidence)
            wait_control(emulator, {'默认工作区', 'Default workspace'})
            evidence['defaultSelected'] = True
            emulator.stop()
            emulator.start()
            emulator.ready('normal')
            flow['bundle'](emulator, True)
            open_sidebar(emulator)
            assert not find(controls(emulator), IMPORT_LABELS | HISTORY_LABELS)
            evidence['noSidebarAfterActivation'] = True
        else:
            with support['model_key'](emulator):
                evidence['enabledReadyMs'] = flow['switch'](emulator, True)
                settings_import(emulator, evidence)
                evidence['disabledReadyMs'] = flow['switch'](emulator, False)
                flow['bundle'](emulator, False)
                open_sidebar(emulator)
                assert not find(controls(emulator), IMPORT_LABELS | HISTORY_LABELS)
                evidence['noSidebarAfterDisable'] = True
            evidence['testCredentialRemoved'] = True
    finally:
        try:
            try:
                if flags is not None:
                    set_onboarding(emulator, flags)
            finally:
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
    parser.add_argument('--first-run', action='store_true', help='Dedicated signed-out emulator, no credentials')
    args = parser.parse_args()
    if not args.first_run and not os.environ.get('MH_TEST_DEEPSEEK_API_KEY'):
        parser.error('MH_TEST_DEEPSEEK_API_KEY is required for the configured-client fixture')
    emulator = support['Emulator'](args.target, 19643)
    forward = ('tcp:19643', 'tcp:19592')
    emulator.hdc('fport', *forward)
    try:
        run(emulator, args.output, onboarding=args.first_run)
    finally:
        emulator.hdc('fport', 'rm', *forward)
