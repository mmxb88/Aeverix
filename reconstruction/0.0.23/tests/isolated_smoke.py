"""Integration test against freshly built non-race CLI and MCP executables.
Linux amd64 only; verify actual kernel limits independently with native probes.
"""
import json, os, pathlib, resource, signal, subprocess, sys, tempfile, time
cli, mcp = map(str, map(pathlib.Path, sys.argv[1:3]))
count = 0
def check(ok, label):
    global count
    assert ok, label
    count += 1
    print('PASS', label)
def run(args, **kw):
    return subprocess.run(args, capture_output=True, timeout=5, **kw)
with tempfile.TemporaryDirectory() as d:
    p = pathlib.Path(d)/'input.aev'
    for code, expected, budget in [('emit 6*7;', b'42\n',100),('emit "\\xff";', b'\xff\n',100),('fn f(n:int)->int { if n <= 1 { return 1; } return n*f(n-1); } emit f(6);', b'720\n',1000),('emit 1/0;', None,100),('emit 1;',None,1),('emit readFile("x");',None,100),('emit 9223372036854775807+1;',None,100)]:
        p.write_text(code)
        for engine in ('reference','bytecode'):
            a=run([cli,'-allow-emit','-engine',engine,'-budget',str(budget),str(p)])
            b=run([cli,'-allow-emit','-engine','isolated-'+engine,'-budget',str(budget),str(p)])
            check(a.returncode==b.returncode and a.stdout==b.stdout and (b.stdout==expected if expected else b.returncode!=0 and not b.stdout), f'CLI parity {engine} {code[:32]}')
    p.write_text('x'*65537)
    check(run([cli,'-allow-emit','-engine','isolated-bytecode',str(p)]).returncode!=0,'oversized source rejected')
    check(run([cli,'--aevrix-internal-worker'],input=b'{"Code":"emit 1;","Budget":100,"Engine":"reference"}').returncode!=0,'unbounded direct worker refused')
    qs=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25'}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/list'}]
    for i,(engine,budget) in enumerate([('isolated-reference',100),('isolated-bytecode',100),('isolated-bytecode',1),('isolated-bytecode',100)],3):
        qs.append({'jsonrpc':'2.0','id':i,'method':'tools/call','params':{'name':'aevrix_run','arguments':{'code':'emit 6*7;','engine':engine,'budget':budget}}})
    r=run([mcp,'-allow-emit'],input='\n'.join(map(json.dumps,qs)).encode()+b'\n'); assert r.returncode==0,r.stderr
    replies={x['id']:x['result'] for x in map(json.loads,r.stdout.splitlines())}
    check(replies[1]['serverInfo']['version']=='0.0.23','MCP initialize version')
    check('isolated-bytecode' in replies[2]['tools'][0]['inputSchema']['properties']['engine']['enum'],'MCP advertises mode')
    for i in [3,4,6]:check(not replies[i]['isError'] and replies[i]['content'][0]['text']=='42\n',f'MCP result {i}')
    check(replies[5]['isError'],'MCP budget refusal followed by successful fresh worker')
# Independent probe uses the exact prlimit settings used by the supervisor.
limits=['/usr/bin/prlimit','--as=2147483648:2147483648','--cpu=1:1','--core=0:0','--nofile=64:64','--']
r=run(limits+['/usr/bin/python3','-I','-S','-c','import resource as r; print(r.getrlimit(r.RLIMIT_AS),r.getrlimit(r.RLIMIT_CPU),r.getrlimit(r.RLIMIT_CORE),r.getrlimit(r.RLIMIT_NOFILE))'])
check(r.returncode==0 and r.stdout.strip()==b'(2147483648, 2147483648) (1, 1) (0, 0) (64, 64)','kernel limit readback')
r=run(limits+['/usr/bin/python3','-I','-S','-c','import mmap;\ntry: mmap.mmap(-1, 3*1024**3)\nexcept OSError: raise SystemExit(0)\nraise SystemExit(1)'])
check(r.returncode==0,'3 GiB mapping denied under 2 GiB address-space ceiling')
t=time.monotonic();r=run(limits+['/usr/bin/python3','-I','-S','-c','while True: pass']);elapsed=time.monotonic()-t
check(r.returncode==-signal.SIGKILL and elapsed<5,'CPU spin terminated by kernel');print(f'CPU probe wall seconds: {elapsed:.3f}')
print(f'{count} integration assertions passed')
