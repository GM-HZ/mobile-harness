"""Measure the normal plugin page's read sequence and competing automation requests."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import runpy
from statistics import median
import time
import urllib.request
import uuid

support = runpy.run_path(str(Path(__file__).with_name('emulator-recovery.py')))
BUDGET = {'pluginMs': 300, 'scheduleDuringMs': 160}


def read_page(device, result):
    # Resolve the session once, as the browser does. Timing excludes hdc shell setup.
    cookie = device.cookie()

    def request(method):
        body = json.dumps({'type': 'client-request', 'rpcId': str(uuid.uuid4()),
                           'method': method, 'payload': {'args': {}}}).encode()
        req = urllib.request.Request(device.url + '/api/' + method, body, {
            'Content-Type': 'application/json', 'Host': support['HOST_HEADER'], 'Cookie': cookie,
        })
        client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        start = time.perf_counter()
        with client.open(req, timeout=15) as response:
            reply = json.load(response)['result']
        assert reply['ok'], method
        return reply['value'], round(1000 * (time.perf_counter() - start), 1)

    with ThreadPoolExecutor(2) as workers:
        for _ in range(5):
            _, alone = request('schedule/catalog')
            inventory, first = request('pluginInventory/list')
            assert inventory['managementAvailable']
            bundles = workers.submit(request, 'pluginManager/listBundles')
            plugins = workers.submit(request, 'pluginManager/listPlugins')
            time.sleep(.08)
            _, during = request('schedule/catalog')
            # Wait time for the competing request must not inflate the plugin measurement.
            packages, bundle_ms = bundles.result()
            entries, plugin_ms = plugins.result()
            assert packages and entries
            assert [(r['entryId'], r['moduleName'], r.get('meta'), r['enabled']) for r in entries] == [
                (r['entryId'], r['moduleName'], r.get('meta'), r['enabled']) for r in inventory['entries']]
            assert any(row.get('readOnlyReason') == 'management-required' for row in entries)
            display = sorted((r['moduleName'], json.dumps(r.get('meta'), sort_keys=True)) for r in entries)
            digest = hashlib.sha256(json.dumps(display).encode()).hexdigest()
            assert result.setdefault('displaySha256', digest) == digest
            result['samples'].append(dict(inventoryMs=first, bundleMs=bundle_ms, entriesMs=plugin_ms,
                                          pluginMs=round(first + max(bundle_ms, plugin_ms), 1),
                                          scheduleAloneMs=alone, scheduleDuringMs=during))

    result['medians'] = {key: median(row[key] for row in result['samples']) for key in result['samples'][0]}
    result['counts'] = {'entries': len(entries), 'bundles': len(packages)}
    print(result['medians'], flush=True)
    for key, limit in BUDGET.items():
        assert result['medians'][key] <= limit, f'{key} exceeds {limit} ms'
    result['ok'] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    device = support['Emulator'](args.target, 19692)
    assert device.hdc('shell', 'param get const.product.model') == 'emulator'
    forward = ('tcp:19692', 'tcp:19592')
    result = {'ok': False, 'budget': BUDGET, 'samples': []}
    assert 'Forwardport result:OK' in device.hdc('fport', *forward)
    try:
        device.ready('normal')
        read_page(device, result)
    finally:
        device.hdc('fport', 'rm', *forward)
        args.output.parent.mkdir(exist_ok=True, parents=True)
        args.output.write_text(json.dumps(result, indent=2) + '\n')
    print('ENTRY_PERFORMANCE_DONE')


if __name__ == '__main__':
    main()
