"""Native CLI diagnostic integration. The original file is never modified."""
import json
import pathlib
import subprocess
import sys
import tempfile

exe = str(pathlib.Path(sys.argv[1]).resolve())
count = 0

def check(ok):
    global count
    assert ok
    count += 1


def run(code, *flags):
    p = subprocess.run([exe, '-stdin', '-diagnose', *flags], input=code.encode(), capture_output=True, timeout=5)
    return p, json.loads(p.stdout)

for source in ['emit 1/0;', 'assert false;', 'fn f():int = f(); emit f();']:
    p, r = run(source, '-fuel', '1')
    check(p.returncode == 0 and r['status'] == 'ok' and r['diagnostics'] == [])
for source in ['emit 42', 'let x=1\nemit x;', 'emit "é" // comment\n']:
    p, r = run(source)
    check(p.returncode != 0 and r['status'] == 'error')
    f = r['diagnostics'][0]['fix']
    raw = source.encode()
    fixed = raw[:f['start']] + f['replacement'].encode() + raw[f['end']:]
    q = subprocess.run([exe, '-stdin', '-check'], input=fixed, capture_output=True, timeout=5)
    check(f['verified'] and q.returncode == 0)
    check(f['analysis']['required_permissions'] == ['emit'])
for source in ['emit missing', 'emit 1\nemit 2', 'emit 1+true;']:
    p, r = run(source)
    check(p.returncode != 0 and 'fix' not in r['diagnostics'][0])
with tempfile.TemporaryDirectory() as d:
    source = pathlib.Path(d)/'example.aev'
    source.write_bytes(b'emit 42')
    p = subprocess.run([exe, '-diagnose', str(source)], capture_output=True, timeout=5)
    check(p.returncode != 0 and source.read_bytes() == b'emit 42')
for flag in ['-trace', '-check', '-strict', '-version']:
    p = subprocess.run([exe, '-stdin', '-diagnose', flag], input=b'emit 1;', capture_output=True, timeout=5)
    check(p.returncode != 0 and not p.stdout)
print('TOTAL', count, 'diagnostic CLI checks')
