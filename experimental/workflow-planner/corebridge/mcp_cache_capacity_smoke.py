#!/usr/bin/env python3
"""Compare host cache capacities on a repeatable, local MCP workload."""
import argparse
import json
import os
import statistics
import subprocess
import tempfile
from pathlib import Path

from mcp_bound_cache_smoke import request, tasks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('binary')
    parser.add_argument('--rounds', type=int, default=5)
    parser.add_argument('--count', type=int, default=120)
    args = parser.parse_args()
    assert args.rounds > 0 and args.count > 0
    rows = [request(1, 'initialize', {'protocolVersion': '2025-11-25'}),
            request(None, 'notifications/initialized')]
    # Twelve distinct large source programs, one shared sink. Small caches
    # miss repeatedly; this deliberately exercises the retention trade-off.
    prefix = ''.join(f'let v{j} = {j};\n' for j in range(120))
    for i in range(args.count):
        tool = ('aevrix_typedflow', 'aevrix_recordflow')[i % 2]
        ts = tasks(tool)
        ts[0]['code'] = prefix + f'emit {i % 12 + 6};'
        ts[0]['fuel'] = 2000
        rows.append(request(i + 2, 'tools/call', {'name': tool, 'arguments': {'tasks': ts}}))
    payload = ''.join(json.dumps(r) + '\n' for r in rows)
    expected = None
    results = {n: [] for n in (0, 4, 16)}
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(args.rounds):
            order = (0, 4, 16) if i % 2 == 0 else (16, 4, 0)
            for n in order:
                timing = Path(tmp) / 'time'
                done = subprocess.run(['/usr/bin/time', '-f', '%M %e', '-o', str(timing),
                    args.binary, '--workers=1', '--fuel=2100', '--output-bytes=100',
                    '--allow-emit', '--bound-cache', f'--bound-cache-entries={n}'],
                    input=payload, text=True, capture_output=True, timeout=60, check=True,
                    env={**os.environ, 'GOMAXPROCS': '4'})
                assert not done.stderr, done.stderr
                responses = [json.loads(line) for line in done.stdout.splitlines()]
                assert len(responses) == args.count + 1
                for j, r in enumerate(responses[1:]):
                    result = r['result']
                    assert result['isError'] is False, r
                    data = result['structuredContent']
                    value = data['records']['sink']['value'] if j % 2 else data['values']['sink']
                    assert value['int'] == str((j % 12 + 6) * 7)
                if expected is None:
                    expected = done.stdout
                assert done.stdout == expected
                rss, seconds = timing.read_text().split()
                results[n].append((int(rss), float(seconds)))
                print(f'round={i+1} capacity={n} rss_kib={rss} seconds={seconds} parity=ok', flush=True)
        for n, samples in results.items():
            print(f'capacity={n} median_rss_kib={statistics.median(x[0] for x in samples)} median_seconds={statistics.median(x[1] for x in samples)}')
    for n in (-1, 17):
        done = subprocess.run([args.binary, '--bound-cache', f'--bound-cache-entries={n}'], input='', text=True, capture_output=True, timeout=5)
        assert done.returncode != 0 and not done.stdout
    print('invalid_capacity=denied')


if __name__ == '__main__':
    main()
