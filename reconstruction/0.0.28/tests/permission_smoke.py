"""Independent permission checks for CLI, isolated child, WASI, C99, SDKs."""
import pathlib, subprocess, sys, tempfile, base64, json
cli,mcp,wasm,c99=map(lambda s:str(pathlib.Path(s).resolve()),sys.argv[1:5])
root=pathlib.Path(__file__).resolve().parents[1]
count=0
def run(cmd,code=b''):
    return subprocess.run(cmd,input=code,capture_output=True,timeout=10)
def check(ok,name):
    global count
    assert ok,name
    count+=1
    print('PASS',name)
for engine in ('reference','bytecode','isolated-reference','isolated-bytecode'):
    cmd=[cli,'-stdin','-engine',engine]
    for code in (b'emit 42;',b'if false {emit 1;}',b'repeat 0 {emit 1;}',b'fn f()->int {emit 1;return 2;}'):
        p=run(cmd,code);check(p.returncode!=0 and p.stdout==b'' and b'permission denied: emit' in p.stderr,engine+' denial '+str(code))
    p=run(cmd,b'let x=1;');check(p.returncode==0 and p.stdout==b'',engine+' pure')
    p=run(cmd+['-allow-emit'],b'emit 42;');check(p.returncode==0 and p.stdout==b'42\n',engine+' grant')
    p=run(cmd+['-check'],b'emit 1/0;');check(p.returncode==0 and json.loads(p.stdout)['required_permissions']==['emit'],engine+' check only')
for engine in ('reference','bytecode'):
    cmd=['node','--no-warnings',str(root/'tests/run_wasi.mjs'),wasm,'-engine',engine]
    p=run(cmd,b'emit 42;');check(p.returncode!=0 and p.stdout==b'' and b'permission denied: emit' in p.stderr,'WASI denial '+engine)
    p=run(cmd+['-allow-emit'],b'emit 42;');check(p.returncode==0 and p.stdout==b'42\n','WASI grant '+engine)
    p=run(cmd,b'let x=1;');check(p.returncode==0 and not p.stdout,'WASI pure '+engine)
with tempfile.TemporaryDirectory() as d:
    p=pathlib.Path(d)/'p.aev';p.write_text('emit 42;')
    r=run([c99,str(p)]);check(r.returncode!=0 and not r.stdout and b'permission denied: emit' in r.stderr,'C99 denied at generation')
    r=run([c99,'-allow-emit',str(p)]);check(r.returncode==0 and b'AEVRIX reconstruction' in r.stdout,'C99 generation granted')
    p.write_text('let x=1;');r=run([c99,str(p)]);check(r.returncode==0 and bool(r.stdout),'C99 pure generation')
# A bounded child accepts only the explicit host wire grant. Test absence and false.
limits=['/usr/bin/prlimit','--as=2147483648:2147483648','--cpu=1:1','--core=0:0','--nofile=64:64','--',cli,'--aevrix-internal-worker']
for policy in (None,False,True):
    q={'Code':base64.b64encode(b'emit 42;').decode(),'Limits':{'fuel':100,'output_bytes':65536,'list_elements':4096},'Engine':'bytecode'}
    if policy is not None:q['Policy']={'AllowEmit':policy}
    p=run(limits,json.dumps(q).encode());r=json.loads(p.stdout)
    check(p.returncode==0 and ((r['Error']=='permission denied: emit' and not r['Output']) if not policy else base64.b64decode(r['Output'])==b'42\n' and not r['Error']),'bounded worker policy '+str(policy))
sys.path.insert(0,str(root/'sdk/python'))
from aeverix import Client,AevrixError
c=Client(cli)
try:c.run('emit 1;');raise AssertionError('SDK granted without authorization')
except AevrixError as e:check('permission denied' in str(e),'Python default deny')
check(c.run('emit 42;',allow_emit=True)==b'42\n','Python grant')
try:c.run('emit 1;',allow_emit=1);raise AssertionError('SDK invalid grant accepted')
except ValueError:check(True,'Python boolean validation')
print('TOTAL',count)
