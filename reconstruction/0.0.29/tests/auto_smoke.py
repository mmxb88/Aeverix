"""Exercise automatic engine selection on native CLI, WASI and MCP stdio."""
import json, pathlib, subprocess, sys
cli,mcp,wasm=map(lambda p:str(pathlib.Path(p).resolve()),sys.argv[1:4])
runner=str(pathlib.Path(__file__).with_name('run_wasi.mjs'))
n=0
def check(ok,label):
 global n
 assert ok,label
 n+=1
 print('PASS',label)
def run(args,code):return subprocess.run(args,input=code,capture_output=True,timeout=20)
for code,reason,engine in [(b'emit 42;','small_program','reference'),(b'repeat 2 {emit 42;}','repeat','bytecode'),(b'fn f(x:int):int = x; emit f(42);','function','bytecode'),(b'assert true;'*32,'statement_threshold','bytecode'),(b'emit 1/0;','small_program','reference')]:
 p=run([cli,'-stdin','-engine','auto','-plan','-allow-emit'],code)
 report=json.loads(p.stdout)
 check(p.returncode==0 and report['engine']==engine and report['reason']==reason,('plan',reason))
 for mode in ([],['-json'],['-trace']):
  args=['-allow-emit',*mode]
  a=run([cli,'-stdin','-engine','auto',*args],code)
  b=run([cli,'-stdin','-engine',engine,*args],code)
  c=run(['node','--no-warnings',runner,wasm,'-engine','auto',*args],code)
  check((a.returncode,a.stdout,a.stderr)==(b.returncode,b.stdout,b.stderr),(reason,mode,'native parity'))
  check((a.returncode,a.stdout,a.stderr)==(c.returncode,c.stdout,c.stderr),(reason,mode,'WASI parity'))
for flags in (['-plan'],['-json'],['-trace'],[]):
 p=run([cli,'-stdin','-engine','auto',*flags],b'if false { emit 1; }')
 check(p.returncode!=0 and b'permission' in p.stderr,('denial',flags))
for flags in (['-engine','reference','-plan'],['-engine','auto','-plan','-json'],['-engine','auto','-plan','-strict']):
 p=run([cli,'-stdin',*flags],b'')
 check(p.returncode!=0 and not p.stdout,('incompatible',flags))
for flags in (['-fuel','1'],['-output-bytes','0'],['-list-elements','0']):
 p=run([cli,'-stdin','-engine','auto','-allow-emit','-json',*flags],b'repeat 2 {emit ints(1);}')
 check(p.returncode!=0 and 'values' not in json.loads(p.stdout),('atomic limits',flags))
def session(grant):
 rows=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25','capabilities':{},'clientInfo':{'name':'auto-smoke','version':'1'}}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/list'}]
 for i,(engine,fmt,code) in enumerate([('auto','text','repeat 2 {emit 42;}'),('bytecode','text','repeat 2 {emit 42;}'),('auto','structured','emit 42;'),('reference','structured','emit 42;'),('auto','structured','repeat 2 {emit ints(2,3);}'),('bytecode','structured','repeat 2 {emit ints(2,3);}'),('auto','structured','emit 1; assert false;')],3):
  rows.append({'jsonrpc':'2.0','id':i,'method':'tools/call','params':{'name':'aevrix_run','arguments':{'code':code,'engine':engine,'format':fmt}}})
 p=run([mcp]+(['--allow-emit'] if grant else []),b'\n'.join(json.dumps(x).encode() for x in rows)+b'\n')
 check(p.returncode==0 and not p.stderr,'MCP clean transport')
 return {x['id']:x['result'] for x in map(json.loads,p.stdout.splitlines())}
r=session(True)
check('auto' in r[2]['tools'][0]['inputSchema']['properties']['engine']['enum'],'MCP schema')
for a,b in [(3,4),(5,6),(7,8)]:check(r[a]==r[b],('MCP parity',a,b))
check(r[3]['content'][0]['text']=='42\n42\n','MCP output')
check(r[9]['isError'] and 'values' not in r[9]['structuredContent'],'MCP atomic failure')
r=session(False)
check(all(r[i]['isError'] for i in range(3,10)),'MCP permission denial all modes')
print('TOTAL',n)
