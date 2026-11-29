"""Local integration tests for timeout validation, no partial output, and recovery."""
import json,pathlib,subprocess,sys
cli,mcp,wasm=map(lambda p:str(pathlib.Path(p).resolve()),sys.argv[1:4])
runner=str(pathlib.Path(__file__).with_name('run_wasi.mjs'))
n=0
def check(ok,label):
 global n
 assert ok,label
 n+=1;print('PASS',label,flush=True)
def run(args,code):return subprocess.run(args,input=code,capture_output=True,timeout=15)
# Bounded source whose parsing/validation and execution exercise the 1ms path.
# Timing outcomes for native/WASI are load-dependent, so either complete output
# or an atomic deadline refusal is valid; deterministic cancellation in Go tests.
long=b'emit 7;'+b'let x=1;'+b'repeat 800 {let y=ints(1,2,3,4);}' + b'emit 8;'
for engine in ('reference','bytecode','isolated-reference','isolated-bytecode'):
 args=[cli,'-stdin','-allow-emit','-engine',engine]
 for timeout in ('0','1000'):
  p=run(args+['-timeout-ms='+timeout],b'emit 42;');check(p.returncode==0 and p.stdout==b'42\n',(engine,timeout,p.stderr))
 for timeout in ('-1','60001'):
  p=run(args+['-timeout-ms='+timeout],b'emit 42;');check(p.returncode!=0 and not p.stdout and b'invalid timeout' in p.stderr,(engine,timeout))
 p=run(args+['-timeout-ms=1'],long)
 check((p.returncode==0 and p.stdout==b'7\n8\n') or (p.returncode!=0 and not p.stdout and b'deadline exceeded' in p.stderr),(engine,'atomic timeout or completion',p.stderr));print('OBSERVED',engine,'deadline' if p.returncode else 'completed')
for engine in ('reference','bytecode'):
 args=['node','--no-warnings',runner,wasm,'-allow-emit','-engine',engine]
 p=run(args+['-timeout-ms=1000'],b'emit 42;');check(p.returncode==0 and p.stdout==b'42\n',('WASI',engine,p.stderr))
 p=run(args+['-timeout-ms=60001'],b'emit 42;');check(p.returncode!=0 and not p.stdout and b'invalid timeout' in p.stderr,('WASI invalid',engine))
 p=run(args+['-timeout-ms=1'],long);check((p.returncode==0 and p.stdout==b'7\n8\n') or (p.returncode!=0 and not p.stdout and b'deadline exceeded' in p.stderr),('WASI atomic',engine,p.stderr));print('OBSERVED WASI',engine,'deadline' if p.returncode else 'completed')
q=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25'}},{'jsonrpc':'2.0','method':'notifications/initialized'}];expected=[]
def add(name,args,kind):
 i=len(q)+1;q.append({'jsonrpc':'2.0','id':i,'method':'tools/call','params':{'name':name,'arguments':args}});expected.append((i,kind))
for timeout in (0,1001,-1,None,True,1.5,'1'):
 add('aevrix_run',{'code':'emit 1;','timeout_ms':timeout},'invalid');add('aevrix_batch',{'jobs':[{'code':'emit 1;'}],'timeout_ms':timeout},'invalid')
for engine in ('reference','bytecode','isolated-reference','isolated-bytecode'):
 add('aevrix_run',{'code':'emit 42;','timeout_ms':1000,'engine':engine},'success')
 add('aevrix_run',{'code':long.decode(),'timeout_ms':1,'engine':engine},'atomic')
add('aevrix_batch',{'jobs':[{'code':'emit 42;'}],'timeout_ms':1000},'batchsuccess')
add('aevrix_batch',{'jobs':[{'code':long.decode()}]*16,'timeout_ms':1},'batchatomic')
add('aevrix_run',{'code':'emit 42;'},'success')
p=run([mcp,'-allow-emit'],('\n'.join(map(json.dumps,q))+'\n').encode());assert p.returncode==0,p.stderr
r={x['id']:x for x in map(json.loads,p.stdout.splitlines())}
for i,kind in expected:
 x=r[i]
 if kind=='invalid':check(x.get('error',{}).get('code')==-32602,(i,kind));continue
 y=x['result'];text=y['content'][0]['text']
 if kind=='success':check(not y['isError'] and text=='42\n',(i,kind))
 elif kind=='atomic':check((not y['isError'] and text=='7\n8\n') or (y['isError'] and text=='context deadline exceeded'),(i,kind,text))
 elif kind=='batchsuccess':check(not y['isError'] and json.loads(text)[0]['output_base64']=='NDIK',(i,kind))
 else:
  if y['isError']:check(text=='context deadline exceeded',(i,kind,text))
  else:
   rows=json.loads(text);check(len(rows)==16 and all((x.get('error')=='context deadline exceeded' and x['output_base64']=='' and x['steps']==0) or (not x.get('error') and x['output_base64']=='Nwo4Cg==') for x in rows),(i,kind,rows))
print('TOTAL',n)
