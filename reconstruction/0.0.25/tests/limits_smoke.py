"""Integration checks of explicit resource budgets across execution interfaces."""
import base64,json,pathlib,subprocess,sys,tempfile
cli,mcp,gen,wasm=map(lambda p:str(pathlib.Path(p).resolve()),sys.argv[1:5]);runner=str(pathlib.Path(__file__).with_name('run_wasi.mjs'))
n=0
def check(ok,label):
 global n
 assert ok,label
 n+=1;print('PASS',label,flush=True)
def run(args,code=None):return subprocess.run(args,input=code,capture_output=True,timeout=20)
def expect(p,out,err):return p.returncode==(0 if err is None else 1) and p.stdout==out and (p.stderr==b'' if err is None else err.encode() in p.stderr)
big=b'let x="'+b'a'*32767+b'"; repeat 8 {emit x;}'
cases=[(b'emit 42;',100,3,0,b'42\n',None),(b'emit 42;',100,2,0,b'','output limit'),(b'let x=ints();',100,0,0,b'',None),(b'emit 1;',100,0,0,b'','output limit'),(b'emit 1; repeat 2 {let xs=ints(1,2);}',100,10,3,b'','list element budget exhausted'),(b'emit 1; repeat 2 {let xs=ints(1,2);}',100,10,4,b'1\n',None),(big,5000,262144,2048,(b'a'*32767+b'\n')*8,None),(big,5000,262143,2048,b'','output limit'),(b'repeat 10 {emit 1;}',2,100,0,b'','instruction budget exhausted')]
for code,fuel,ob,le,out,err in cases:
 args=['-allow-emit',f'-fuel={fuel}',f'-output-bytes={ob}',f'-list-elements={le}']
 for engine in ('reference','bytecode','isolated-reference','isolated-bytecode'):
  p=run([cli,'-stdin','-engine',engine,*args],code);check(expect(p,out,err),(engine,fuel,ob,le,err,p.stderr[:100]))
 for engine in ('reference','bytecode'):
  p=run(['node','--no-warnings',runner,wasm,'-engine',engine,*args],code);check(expect(p,out,err),('WASI',engine,ob,le,err))
 with tempfile.TemporaryDirectory() as tmp:
  root=pathlib.Path(tmp);src=root/'p.aev';src.write_bytes(code);p=run([gen,*args,str(src)]);assert p.returncode==0,p.stderr
  c=root/'p.c';c.write_bytes(p.stdout)
  for cc in ('gcc','clang'):
   exe=root/cc;p=run([cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-O1','-fsanitize=undefined','-fno-sanitize-recover=all',str(c),'-o',str(exe)]);assert p.returncode==0,p.stderr
   check(expect(run([str(exe)]),out,err),('C99',cc,ob,le,err))
   check(expect(run([str(exe),str(fuel+1)]),b'','invalid budget'),('C99 cannot raise fuel',cc,fuel))
for args in [['-fuel=0'],['-fuel=10001'],['-fuel=10','-budget=11'],['-output-bytes=-1'],['-output-bytes=262145'],['-list-elements=-1'],['-list-elements=4097']]:
 check(run([cli,'-stdin',*args],b'let a=1;').returncode!=0,('invalid CLI',args))
p=run([cli,'-stdin','-check','-fuel=5000','-output-bytes=262144','-list-elements=2048'],b'emit 1/0;');check(p.returncode==0 and json.loads(p.stdout)['limits']=={'fuel':5000,'output_bytes':262144,'list_elements':2048},'check reports limits without evaluation')
q=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25'}},{'jsonrpc':'2.0','method':'notifications/initialized'}];checks=[]
def add(name,args,kind,expected):
 i=len(q)+1;q.append({'jsonrpc':'2.0','id':i,'method':'tools/call','params':{'name':name,'arguments':args}});checks.append((i,kind,expected))
for engine in ('reference','bytecode','isolated-reference','isolated-bytecode'):
 for code,ob,le,err,out in [('emit 42;',3,0,False,'42\n'),('emit 42;',2,0,True,'output limit'),('emit count(ints(1));',5,0,True,'list element budget exhausted')]:add('aevrix_run',dict(code=code,engine=engine,output_bytes=ob,list_elements=le),'result',(err,out))
for key,v in [('output_bytes',65537),('output_bytes',None),('output_bytes',True),('output_bytes',-1),('list_elements',4097),('list_elements',1.2)]:
 add('aevrix_run',{'code':'emit 1;',key:v},'error',-32602);add('aevrix_batch',{'jobs':[{'code':'emit 1;',key:v}]},'error',-32602)
add('aevrix_batch',{'jobs':[{'code':'emit 42;','output_bytes':2},{'code':'emit 42;','output_bytes':3},{'code':'emit count(ints(1));','list_elements':0},{'code':'emit count(ints(1));','list_elements':1}]},'batch',None)
p=run([mcp,'-allow-emit'],('\n'.join(map(json.dumps,q))+'\n').encode());assert p.returncode==0,p.stderr;r={x['id']:x for x in map(json.loads,p.stdout.splitlines())}
for i,k,v in checks:
 if k=='error':check(r[i]['error']['code']==v,('MCP invalid',i))
 elif k=='result':check((r[i]['result']['isError'],r[i]['result']['content'][0]['text'])==v,('MCP result',i))
 else:
  rows=json.loads(r[i]['result']['content'][0]['text']);check([x['sequence'] for x in rows]==[1,2,3,4] and rows[0]['error']=='output limit' and rows[2]['error']=='list element budget exhausted' and not rows[0]['output_base64'] and not rows[2]['output_base64'] and base64.b64decode(rows[1]['output_base64'])==b'42\n' and base64.b64decode(rows[3]['output_base64'])==b'1\n','MCP batch limits and atomic admission')
print('TOTAL',n)
