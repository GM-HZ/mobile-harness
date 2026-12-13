"""Shared ArkWeb controls for dedicated emulator scenarios."""
import json
import re
import time
import uuid

APP_ID = 'org.sayact.nodepoc'
ACCOUNT = {'开始使用', 'Get started'}
PREVIEW = {'预览版说明', 'Preview Notice'}


def controls(emulator, bundle=APP_ID):
    remote = '/data/local/tmp/mh-arkweb-layout-' + uuid.uuid4().hex + '.json'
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
    visible = [row for row in rows if row['type'] in {'dialog', 'heading'}]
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
    for key in ('welcomeNoticeVersion',):
        section.pop(key, None)
        if key in flags:
            section[key] = flags[key]
    emulator.rpc('settings/replace', {'ns': current['ns'], 'section': section,
                                      'expectedRevision': current['revision']})
