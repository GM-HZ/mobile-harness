"""Require a real self Office tool conversion on the connected Mate 60."""
import argparse
import base64
import json
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
import time
import uuid

here = Path(__file__).parent
probe = runpy.run_path(str(here / 'mate60-proot-exec.py'))
lab = runpy.run_path(str(here.parents[1] / 'scripts/adaptation/device_lab.py'))
fixtures = runpy.run_path(str(here / 'emulator-office.py'))['fixtures']
PORT = ('tcp:19686', 'tcp:19592')


def invoke(device, session, name, args, evidence):
    evidence['stage'] = name
    instruction = f'Call {name} exactly once with precisely ' + json.dumps(args) + '. No other tools. Report and stop.'
    calls, results, _ = probe['prompt'](device, session, instruction, timeout=360)
    evidence['toolCalls'][name] = [call['name'] for call in calls]
    assert len(calls) == len(results) == 1 and calls[0]['name'] == name
    assert json.loads(calls[0]['arguments']) == args and not results[0]['isError']
    return probe['texts'](results)


def timeline(device):
    lines = device.app('cat alpine/tmp/dsh-native-timeline.log').splitlines()
    return [json.loads(line) for line in lines if '"office-' in line and line.startswith('{')]


def convert(device, default, evidence):
    folder = 'alpine/workspace-native/office-' + uuid.uuid4().hex
    owner = folder + '/.owner-' + uuid.uuid4().hex
    workspace = session = None
    assert device.app(f'mkdir {folder} && touch {owner} && printf OK') == 'OK'
    try:
        with tempfile.TemporaryDirectory() as tmp:
            fixtures(Path(tmp), 'MH_DOC_' + uuid.uuid4().hex)
            probe['upload_file'](device, folder + '/input.docx', (Path(tmp) / 'input.docx').read_bytes())
        native = probe['FILES'] + '/' + folder
        created = device.rpc('workspace/create', {'request': {'path': native}})
        assert created['created']
        workspace = created['workspace']['workspaceId']
        session = device.rpc('session/create', {'request': {'workspaceId': workspace}})['sessionId']
        probe['select_default_model'](device, session, default)
        before = len(timeline(device))
        assert 'office' in invoke(device, session, 'skill', {'name': 'office'}, evidence)
        result = invoke(device, session, 'document_convert', {'input': native + '/input.docx', 'format': 'pdf'}, evidence)
        evidence['stage'] = 'pdf'
        path = re.search(r': (/[^\n]+)\nCopy this temporary file', result)[1]
        assert path.startswith(probe['FILES'] + '/') and re.fullmatch(r'[A-Za-z0-9._/-]+', path) and '..' not in path
        pdf = base64.b64decode(device.app('base64 ' + path[len(probe['FILES']) + 1:]))
        assert pdf.startswith(b'%PDF-') and pdf.rstrip().endswith(b'%%EOF') and '1 page' in result
        evidence.update(pdfBytes=len(pdf), pages=1)
        evidence['stage'] = 'worker'
        trace = timeline(device)
        capability = [e for e in trace if e['event'] == 'office-native-capability'][-1]
        assert capability['available'] and capability['engine'] == 'arkweb' and capability['value'] == 42
        current = trace[before:]
        ended = [e for e in current if e['event'] == 'office-operation-ended' and e['method'] == 'convert']
        assert len(ended) == 1 and ended[0]['code'] == 'completed'
        assets = [e['status'] for e in current if e['event'] == 'office-assets-ready']
        assert assets in ([], ['installed'], ['cached'])
        stages = [e['event'] for e in current]
        assert stages.count('office-assets-download') == int(assets == ['installed'])
        if assets:
            assert stages.index('office-native-capability') < stages.index('office-assets-requested')
            assert stages.index('office-assets-requested') < stages.index('office-assets-ready') < stages.index('office-operation-running')
        assert device.app('ls mh-office | wc -l').strip() == '0'
        evidence.update(engine='arkweb', probeValue=42, delivery=assets[0] if assets else 'active',
                        conversionMs=ended[0]['elapsedMs'], ticketsReleased=True)
        evidence['stage'] = 'worker-idle'
        worker = ended[0]['id']
        started = time.monotonic()
        while True:
            reaped = [e for e in timeline(device) if e['event'] == 'office-worker-reaped' and e['id'] == worker]
            if reaped:
                assert len(reaped) == 1 and not reaped[0].get('signal')
                break
            assert time.monotonic() - started < 35, 'idle worker still resident'
            time.sleep(1)
        evidence.update(workerReaped=True, idleReapMs=reaped[0]['ms'] - ended[0]['ms'])
    finally:
        if session:
            archived = device.rpc('workspace/archiveSession', {'request': {'sessionId': session, 'stopActivity': True}})
            assert session in archived['archivedSessionIds']
        if workspace:
            assert device.rpc('workspace/delete', {'request': {'workspaceId': workspace}})['deleted']
        assert device.app(f'test -f {owner} && test ! -L {folder} && rm -rf {folder} && printf OK') == 'OK'
        evidence['fixtureRemoved'] = True


def run(device, evidence):
    assert lab['detect'](device.target) and device.hdc('shell', 'param get const.product.model') == 'BRA-AL00'
    assert device.self_build() and PORT[0] not in device.hdc('fport', 'ls')
    evidence['versionCode'] = lab['status'](device.target)['versionCode']
    assert 'Forwardport result:OK' in device.hdc('fport', *PORT)
    try:
        assert device.ready(timeout=120)
        catalog = device.rpc('models/catalog', {})
        default = catalog['default']
        assert default['provider'] == 'deepseek-account' and catalog['routableProviders'] == ['deepseek-account']
        assert not any(x['running'] for x in device.rpc('session/list', {'_request': {}})['items'])
        convert(device, default, evidence)
        assert device.ready(timeout=40) and lab['status'](device.target)['versionCode'] == evidence['versionCode']
    finally:
        device.hdc('fport', 'rm', *PORT)
    evidence.update(stage='complete', ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    evidence = dict(stage='preflight', ok=False, toolCalls={},
                    commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip())
    try:
        run(probe['Device'](args.target, 19686), evidence)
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
