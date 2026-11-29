"""Raw stdio adversarial and structured-result tests (native or npm launcher)."""
import json, pathlib, subprocess, sys
exe = str(pathlib.Path(sys.argv[1]).resolve())
count=0
def check(ok,label):
    global count
    assert ok,label
    count+=1
    print('PASS',label)
def req(method,params=None,i=1):
    x={'jsonrpc':'2.0','id':i,'method':method}
    if params is not None:x['params']=params
    return json.dumps(x).encode()
def run(rows,grant=True):
    p=subprocess.run([exe]+(['--allow-emit'] if grant else []),input=b'\n'.join(rows)+b'\n',capture_output=True,timeout=15)
    check(p.returncode==0 and not p.stderr,'clean transport')
    return [json.loads(line) for line in p.stdout.splitlines()]
init=req('initialize',{'protocolVersion':'2025-11-25','capabilities':{},'clientInfo':{'name':'strict-smoke','version':'1'}},1)
ready=b'{"jsonrpc":"2.0","method":"notifications/initialized"}'
invalid=[(b'{bad',-32700),(b'{"jsonrpc":"2.0","id":2,"method":"ping","method":"tools/list"}',-32600),(b'{"jsonrpc":"2.0","id":2,"method":"ping","params":{"_meta":{"x":1,"\\u0078":2}}}',-32600),(b'{"jsonrpc":"2.0","id":"\xff","method":"ping"}',-32700),(b'{"jsonrpc":"2.0","id":"\\ud800","method":"ping"}',-32700),(b'{"jsonrpc":"2.0","id":1.1,"method":"ping"}',-32600),(b'{"jsonrpc":"2.0","id":null,"method":"ping"}',-32600),(b'{"JSONRPC":"2.0","id":1,"method":"ping"}',-32600),(b'{"jsonrpc":"2.0","id":1,"method":"ping","params":null}',-32602),(b'{"jsonrpc":"2.0","id":1,"method":"ping","params":{"_meta":{"a":'+b'['*33+b'0'+b']'*33+b'}}}',-32600),(b'{"jsonrpc":"2.0","id":1,"method":"ping","params":{"_meta":{"a":['+b'0,'*32768+b'0]}}}',-32600)]
rows=run([x for x,_ in invalid]+[req('ping',i=9223372036854775807)])
check(len(rows)==len(invalid)+1,'one response per invalid frame and ping')
for r,(_,code) in zip(rows,invalid):check(r['error']['code']==code,'strict rejection '+str(code))
check(rows[-1]['id']==9223372036854775807 and rows[-1]['result']=={},'exact int64 ID, recovery')
rows=run([init,b'{"jsonrpc":"2.0","method":"notifications/initialized","params":{"bad":1}}',req('tools/list',i=2),ready,req('tools/list',i=3)])
check(len(rows)==3 and rows[1]['error']['code']==-32002 and 'result' in rows[2],'invalid notification cannot ready session')
check(rows[2]['result']['tools'][0]['inputSchema']['properties']['format']['enum']==['text','structured'],'advertised optional format')
def call(code,engine='reference',i=4,**kw):
    return req('tools/call',{'name':'aevrix_run','arguments':{'code':code,'engine':engine,'format':'structured',**kw}},i)
code=r'emit 9223372036854775807; emit false; emit "\xff"; emit ints(10,20);'
rows=run([init,ready,call(code),call(code,'bytecode',5),call('emit 9; assert false;',i=6),call('emit 9;',i=7,output_bytes=1),call('emit 9;','isolated-bytecode',8),call('let x=1;',i=9),req('tools/call',{'name':'aevrix_run','arguments':{'code':'emit 42;'}},10)])
a,b=rows[1:3]
check(a['result']==b['result'],'direct engines exact result parity')
v=a['result']['structuredContent'];check(json.loads(a['result']['content'][0]['text'])==v,'text fallback exact')
check(v['values']==[{'type':'int','int':'9223372036854775807'},{'type':'bool','bool':False},{'type':'string','string_base64':'/w=='},{'type':'ints','ints':['10','20']}],'exact typed values')
for r in rows[3:5]:check(r['result']['isError'] and 'values' not in r['result']['structuredContent'],'atomic failure')
check(rows[5]['error']['code']==-32602,'isolated format rejected')
check(rows[6]['result']['structuredContent']['values']==[],'empty results')
check(rows[7]['result']['content'][0]['text']=='42\n' and 'structuredContent' not in rows[7]['result'],'legacy text unchanged')
rows=run([init,ready,call('if false {emit 1;}'),call('let x=1;',i=5)],False)
check(rows[1]['result']['structuredContent']['error']=='permission_denied' and 'values' not in rows[1]['result']['structuredContent'],'default deny')
check(rows[2]['result']['structuredContent']['values']==[],'pure call without grant')
# 64 KiB of language output with control bytes expands on serialization.
rows=run([init,ready,call(r'let x="\x01\x01\x01\x01\x01\x01\x01\x01\x01\x01"; repeat 2000 {emit x;}')])
check(len(rows[1]['result']['structuredContent']['values'])==2000,'large structured response')
p=subprocess.run([exe],input=b'x'*(6*65536+4097)+b'\n',capture_output=True,timeout=5)
check(p.returncode!=0 and not p.stdout,'oversized frame closes transport')
print('TOTAL',count)
