"""Seed upstream sessions for the translation and overflow scenarios on loopback."""
import http.client
import io
import json
from pathlib import Path
import runpy
from urllib.parse import urlencode, urlsplit
import uuid
import zipfile

lsp = runpy.run_path(str(Path(__file__).with_name('emulator-lsp-lifecycle.py')))
agent = lsp['agent']
support = agent['support']
PROFILE = 'alpine/native-benchmark-home/profiles/web'
ROUTE = '/api/deepseek-chat-import/archive'
HOST_HEADER = '127.0.0.1:19592'
MODEL = {'provider': 'deepseek-official', 'model': 'deepseek-flash', 'reasoningEffort': 'off'}
ARCHIVE_TIME = '2026-11-11T02:00:00.000Z'
PROMPT_TIME = '2026-11-11T02:00:01.000Z'
ANSWER_TIME = '2026-11-11T02:00:04.000Z'
FILENAMES = ['fixture.png', 'report.pdf']
SOURCE_PNG = Path('vendor/repos/dsh/packages/experimental/skill-badge/assets/dsh-badge.png')


def archive_bytes(marker, png, *, version=3, manifest=True, text_title='导入：存档核对'):
    image_id = str(uuid.uuid4())
    path = f'chat_sessions/picture_files/{image_id}_{FILENAMES[0]}'
    text_content = [
        {'type': 'THINK', 'content': 'Search only the archived export context.', 'elapsed_secs': .5},
        {'type': 'TOOL_SEARCH', 'queries': ['archive fixture'],
         'results': [{'url': 'https://example.invalid/fixture', 'title': 'Archived result',
                      'snippet': 'Synthetic archived record', 'published_at': None, 'site_name': None}]},
        {'type': 'RESPONSE', 'content': 'The archive verification code is ' + marker + '.'},
    ]
    files = [
        {'id': image_id, 'file_name': FILENAMES[0], 'file_size': len(png), 'token_usage': 0,
         'inserted_at': PROMPT_TIME, 'export_path': path, 'is_image': True, 'width': 726, 'height': 120},
        {'id': str(uuid.uuid4()), 'file_name': FILENAMES[1], 'file_size': 123, 'token_usage': 0,
         'inserted_at': PROMPT_TIME, 'export_path': None, 'is_image': False},
    ]

    def conversation(cid, title, request, response):
        return {'id': cid, 'title': title, 'inserted_at': ARCHIVE_TIME, 'current_message_id': 2, 'messages': [
            {'id': 1, 'parent_id': None, 'role': 'USER', 'status': 'FINISHED',
             'inserted_at': PROMPT_TIME, 'fragments': request},
            {'id': 2, 'parent_id': 1, 'role': 'ASSISTANT', 'status': 'FINISHED',
             'inserted_at': ANSWER_TIME, 'fragments': response},
            {'id': 3, 'parent_id': 1, 'role': 'ASSISTANT', 'status': 'FINISHED',
             'inserted_at': ANSWER_TIME, 'fragments': [{'type': 'RESPONSE', 'content': 'DISCARDED_BRANCH'}]},
        ]}

    text = conversation('text', text_title, [{'type': 'REQUEST', 'content': 'Keep the archive verification code.'}], text_content)
    picture = conversation('picture', '图片与文件卡片',
                           [{'type': 'FILE', 'files': files}, {'type': 'REQUEST', 'content': 'Describe the attached picture.'}],
                           [{'type': 'RESPONSE', 'content': 'This is the archived DSH badge.'}])
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        if manifest:
            archive.writestr('manifest.json', json.dumps({'export_format_version': version}))
        index = [{'id': cid, 'title': title, 'pinned': False, 'inserted_at': ARCHIVE_TIME,
                  'updated_at': f'2026-11-11T02:00:0{rank}.000Z', 'message_count': 3}
                 for cid, title, rank in [('bad', 'Damaged', 6), ('text', text['title'], 5), ('picture', picture['title'], 4)]]
        archive.writestr('chat_session_index.json', json.dumps(index, ensure_ascii=False))
        archive.writestr(path, png)
        archive.writestr('chat_sessions/bad.json', '{incorrect JSON')
        archive.writestr('chat_sessions/picture.json', json.dumps(picture, ensure_ascii=False))
        archive.writestr('chat_sessions/text.json', json.dumps(text, ensure_ascii=False))
    return buffer.getvalue()


def route(workspace):
    return ROUTE + '?' + urlencode({'workspaceId': workspace})


def connection(emulator):
    url = urlsplit(emulator.url)
    return http.client.HTTPConnection(url.hostname, url.port, timeout=15)


def upload(emulator, workspace, body):
    client = connection(emulator)
    headers = {'Host': HOST_HEADER, 'Content-Type': 'application/octet-stream', 'Cookie': emulator.cookie()}
    try:
        client.request('POST', route(workspace), body, headers)
        response = client.getresponse()
        data = response.read()
        content_type = response.getheader('content-type', '').split(';', 1)[0]
        lines = [json.loads(row) for row in data.splitlines()] if content_type == 'application/x-ndjson' else []
        return response.status, lines
    finally:
        client.close()
