#!/usr/bin/env python3
"""Aevrix Capacity Advisor — pre-release candidate; offline measurement analysis."""
import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

MAX_INPUT = 4 * 1024 * 1024
MAX_RECORDS = 10000


def number(x, name, lo, hi):
    if type(x) not in (int, float) or not math.isfinite(x) or not lo <= x <= hi:
        raise ValueError(f'invalid {name}')
    return x


def integer(x, name, lo, hi):
    if type(x) is not int:
        raise ValueError(f'invalid {name}')
    return number(x, name, lo, hi)


def label(x, name):
    if not isinstance(x, str) or not x.strip() or len(x) > 128:
        raise ValueError(f'invalid {name}')
    return x


def unique_object(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError('duplicate JSON field')
        d[k] = v
    return d


def analyze(records, workload, agents, min_trials=3, min_completion=0.99,
            min_rate=1.0, max_p99_ms=250.0, max_memory_fraction=0.8):
    label(workload, 'workload'); integer(agents, 'agents', 1, 100000)
    integer(min_trials, 'min_trials', 2, 1000)
    number(min_completion, 'min_completion', 0.0, 1.0)
    number(min_rate, 'min_rate', 0.0, 1e12)
    number(max_p99_ms, 'max_p99_ms', 0.000001, 1e12)
    number(max_memory_fraction, 'max_memory_fraction', 0.000001, 1.0)
    if not isinstance(records, list) or not 1 <= len(records) <= MAX_RECORDS:
        raise ValueError('invalid record count')
    groups = defaultdict(list)
    seen = set()
    for row in records:
        if not isinstance(row, dict):
            raise ValueError('record must be an object')
        w = label(row.get('workload'), 'workload')
        a = integer(row.get('agents'), 'agents', 1, 100000)
        if w != workload or a != agents:
            continue
        env = label(row.get('environment'), 'environment')
        rev = label(row.get('revision'), 'revision')
        trial = label(row.get('trial'), 'trial')
        cpu = number(row.get('vcpu'), 'vcpu', 0.01, 1024)
        mem = integer(row.get('memory_mib'), 'memory_mib', 1, 10**8)
        attempted = integer(row.get('attempted'), 'attempted', 1, 10**9)
        completed = integer(row.get('completed'), 'completed', 0, attempted)
        elapsed = number(row.get('elapsed_ms'), 'elapsed_ms', 0.000001, 1e12)
        p99 = row.get('p99_ms')
        if completed == 0:
            if p99 is not None:
                raise ValueError('p99 must be null when nothing completes')
        else:
            number(p99, 'p99_ms', 0, elapsed)
        peak = number(row.get('peak_mib'), 'peak_mib', 0.000001, 10**9)
        oom = row.get('oom')
        if type(oom) is not bool:
            raise ValueError('oom must be boolean')
        if row.get('outputs_verified') is not True:
            raise ValueError('verified outputs required')
        cost = row.get('usd_per_hour')
        if cost is not None:
            number(cost, 'usd_per_hour', 0.0, 1e6)
        key = (env, rev, cpu, mem)
        if (key, trial) in seen:
            raise ValueError('duplicate trial')
        seen.add((key, trial))
        groups[key].append((completed/attempted, completed*1000/elapsed, p99, peak, oom, cost))
    result = []
    for (env, rev, cpu, mem), trials in sorted(groups.items()):
        completion = min(t[0] for t in trials)
        rate = min(t[1] for t in trials)
        latency = None if any(t[2] is None for t in trials) else max(t[2] for t in trials)
        peak = max(t[3] for t in trials)
        reasons = []
        if len(trials) < min_trials: reasons.append('insufficient_trials')
        if completion < min_completion: reasons.append('completion_below_target')
        if rate < min_rate: reasons.append('throughput_below_target')
        if latency is None or latency > max_p99_ms: reasons.append('latency_above_target_or_missing')
        if peak / mem > max_memory_fraction: reasons.append('memory_headroom_below_target')
        if not all(t[0] > 0 for t in trials): reasons.append('no_completed_requests')
        if any(t[4] for t in trials): reasons.append('oom_observed')
        costs = {t[5] for t in trials}
        if len(costs) != 1:
            raise ValueError('inconsistent declared cost across trials')
        result.append(dict(environment=env, revision=rev, vcpu=cpu, memory_mib=mem,
                           trials=len(trials), min_completion=completion,
                           min_completed_per_second=rate, max_p99_ms=latency,
                           max_peak_mib=peak, usd_per_hour=costs.pop(),
                           qualifies=not reasons, reasons=reasons))
    # Never rank unrelated environments/revisions together or estimate absent prices.
    rankings = []
    for env, rev in sorted({(r['environment'], r['revision']) for r in result}):
        eligible = [r for r in result if r['environment']==env and r['revision']==rev and r['qualifies']]
        cost_ranked = bool(eligible) and all(r['usd_per_hour'] is not None for r in eligible)
        eligible.sort(key=lambda r: ((r['usd_per_hour'],) if cost_ranked else ()) +
                      (r['vcpu'], r['memory_mib'], -r['min_completed_per_second']))
        rankings.append(dict(environment=env, revision=rev,
                             basis='declared_hourly_cost_then_resources' if cost_ranked else 'vcpu_then_memory',
                             recommended=eligible[0] if eligible else None))
    return dict(schema_version=1, workload=workload, agents=agents,
                thresholds=dict(min_trials=min_trials,min_completion=min_completion,min_rate=min_rate,max_p99_ms=max_p99_ms,max_memory_fraction=max_memory_fraction),
                matching_trials=sum(len(v) for v in groups.values()),
                configurations=result, recommendations=rankings,
                note='Observed trials only; no confidence interval, SLA or extrapolation. Inputs and prices are caller supplied.')


def main():
    def sandbox_verify(license_path, trust_path):
        from license_guard import verify_files
        return verify_files(license_path, trust_path)
    return _main(sandbox_verify)


def _main(verify_files):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input', type=Path); p.add_argument('--workload',required=True)
    p.add_argument('--agents',type=int,required=True);p.add_argument('--min-trials',type=int,default=3)
    p.add_argument('--min-completion',type=float,default=.99);p.add_argument('--min-rate',type=float,default=1)
    p.add_argument('--max-p99-ms',type=float,default=250);p.add_argument('--max-memory-fraction',type=float,default=.8)
    p.add_argument('--license-file', type=Path, required=True)
    p.add_argument('--trust-config', type=Path, required=True)
    a=p.parse_args()
    try:
        verify_files(a.license_file, a.trust_config)
    except (ValueError, ImportError):
        print('License verification unavailable or denied',file=sys.stderr);return 3
    try:
        with a.input.open('rb') as f: raw=f.read(MAX_INPUT+1)
        if len(raw)>MAX_INPUT: raise ValueError('input exceeds 4 MiB')
        data=json.loads(raw,object_pairs_hook=unique_object,parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite JSON')))
        out=analyze(data,a.workload,a.agents,a.min_trials,a.min_completion,a.min_rate,a.max_p99_ms,a.max_memory_fraction)
        print(json.dumps(out,indent=2,allow_nan=False));return 0
    except (OSError,ValueError,TypeError,OverflowError,RecursionError) as e:
        print(f'Invalid input: {e}',file=sys.stderr);return 2

if __name__=='__main__': sys.exit(main())
