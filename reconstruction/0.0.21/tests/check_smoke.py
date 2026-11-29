"""Independent CLI static analysis and strict validation integration checks."""
import json, subprocess, sys, pathlib
cli=str(pathlib.Path(sys.argv[1]).resolve())
count=0
def run(code,*args):
    return subprocess.run([cli,'-stdin','-allow-emit',*args],input=code.encode(),capture_output=True,timeout=5)
def check(ok,label):
    global count
    assert ok,label
    count+=1
    print('PASS',label)
for engine in ('reference','bytecode','isolated-reference','isolated-bytecode'):
    for code in ('assert false; emit 1/0;','fn f():int = f(); emit f();'):
        p=run(code,'-check','-engine',engine,'-budget','1')
        check(p.returncode==0 and not p.stderr and json.loads(p.stdout)['required_permissions']==['emit'],engine+' analysis without execution')
    p=run('if false {emit missing;} emit 42;','-strict','-engine',engine)
    check(p.returncode!=0 and not p.stdout and b'undefined' in p.stderr,engine+' strict rejection')
    p=run('fn f(a:int,b:int):int = a*b+10; emit f(7,6);','-strict','-engine',engine)
    check(p.returncode==0 and p.stdout==b'52\n',engine+' expression function')
    p=run('if false {emit missing;} emit 42;','-engine',engine)
    check(p.returncode==0 and p.stdout==b'42\n',engine+' legacy compatibility')
p=run('let x=1;','-check'); check(p.returncode==0 and json.loads(p.stdout)['required_permissions']==[], 'no permission required')
p=run('if false {emit missing;}','-check');check(p.returncode!=0 and not p.stdout,'invalid branch rejected')
p=run('fn f():int = 1; let x=f();','-check');check(p.returncode==0 and json.loads(p.stdout)['functions']==1 and json.loads(p.stdout)['variables']==1,'analysis counts')
print('TOTAL',count)
