#!/usr/bin/env python3
"""Compare fresh vs bounded shared observations on a local MCP workload."""
import argparse
import json
import os
import statistics
import subprocess
import time

from mcp_bound_cache_smoke import request, tasks


def main():
    p = argparse.ArgumentParser()
    p.add_argument('binary')
    p.add_argument('--rounds', type=int, default=5)
    p.add_argument('--count', type=int, default=500)
    a = p.parse_args()
    assert a.count > 0 and a.rounds > 0
    rows = [request(1, 'initialize', {'protocolVersion': '2025-11-25'}),
            request(None, 'notifications/initialized')]
    for i in range(a.count):
        tool = ('aevrix_typedflow', 'aevrix_recordflow')[i % 2]
        rows.append(request(i + 2, 'tools/call', {'name': tool, 'arguments': {'tasks': tasks(tool)}}))
    payload = ''.join(json.dumps(r) + '\n' for r in rows)
    flags = ['--workers=4', '--fuel=200', '--output-bytes=100', '--allow-emit',
             '--bound-cache', '--adaptive-cache', '--adaptive-dispatch']
    timings = {0: [], 10: []}
    for i in range(a.rounds):
        outputs = {}
        for ms in ((0, 10) if i % 2 == 0 else (10, 0)):
            start = time.monotonic_ns()
            done = subprocess.run([a.binary, *flags, f'--resource-sample-interval={ms}ms'],
                                  input=payload, text=True, capture_output=True, timeout=60, check=True,
                                  env={**os.environ, 'GOMAXPROCS': '4'})
            elapsed = (time.monotonic_ns() - start) / 1e6
            assert not done.stderr, done.stderr
            replies = [json.loads(r) for r in done.stdout.splitlines()]
            assert len(replies) == a.count + 1
            for j, r in enumerate(replies[1:]):
                assert r['id'] == j + 2 and r['result']['isError'] is False
                d = r['result']['structuredContent']
                v = d['records']['sink']['value'] if j % 2 else d['values']['sink']
                assert v['type'] == 'int' and v['int'] == '42'
            outputs[ms] = done.stdout
            timings[ms].append(elapsed)
            print(f'round={i+1} interval_ms={ms} elapsed_ms={elapsed:.3f} calls={a.count}', flush=True)
        assert outputs[0] == outputs[10], 'response mismatch'
    for ms, values in timings.items():
        print(f'interval_ms={ms} median_ms={statistics.median(values):.3f}')
    for flags in (['--adaptive-cache', '--bound-cache', '--resource-sample-interval=-1ms'],
                  ['--adaptive-workers', '--resource-sample-interval=101ms'],
                  ['--resource-sample-interval=10ms']):
        done = subprocess.run([a.binary, *flags], input='', text=True, capture_output=True, timeout=5)
        assert done.returncode != 0 and not done.stdout
    print('parity=ok invalid_flags=denied')


if __name__ == '__main__':
    main()
