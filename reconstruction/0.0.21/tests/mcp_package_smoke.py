#!/usr/bin/env python3
"""Independent JSON-RPC client for a locally installed npm tarball."""
import base64, json, os, subprocess, tempfile, sys, pathlib
archive=pathlib.Path(sys.argv[1]).resolve()
count=0
def check(ok,label):
    global count
    assert ok,label
    count+=1
    print('PASS',label)
with tempfile.TemporaryDirectory() as d:
    root=pathlib.Path(d);(root/'package.json').write_text('{"name":"offline-test","version":"1.0.0","private":true}')
    subprocess.run(['npm','install','--offline','--ignore-scripts','--no-audit','--no-fund',str(archive)],cwd=root,check=True,capture_output=True)
    command=root/'node_modules/.bin/aeverix-mcp'
    for version in ('2025-06-18','2025-11-25','unknown'):
        q=[]
        def add(method,params=None,notification=False):
            row={'jsonrpc':'2.0','method':method}
            if not notification:row['id']=len(q)+1
            if params is not None:row['params']=params
            q.append(row);return row.get('id')
        early=add('tools/list');init=add('initialize',{'protocolVersion':version,'capabilities':{},'clientInfo':{'name':'independent-smoke','version':'1'}})
        add('notifications/initialized',notification=True);listing=add('tools/list');ping=add('ping')
        calls=[]
        for engine in ('reference','bytecode','isolated-reference','isolated-bytecode'):
            calls.append(add('tools/call',{'name':'aevrix_run','arguments':{'code':'emit 6*7;','engine':engine}}))
        batch=add('tools/call',{'name':'aevrix_batch','arguments':{'jobs':[{'code':'emit 6*7;'},{'code':'emit 1/0;'},{'code':'emit \"\\xff\";'}]}})
        historical=add('tools/call',{'name':'aevrix_run','arguments':{'code':'let budget=100; let cost=12*3; assert cost<budget; emit budget-cost; emit "approved";','engine':'bytecode'}})
        refused=add('tools/call',{'name':'aevrix_run','arguments':{'code':'emit 1; assert false;'}})
        assert_batch=add('tools/call',{'name':'aevrix_batch','arguments':{'jobs':[{'code':'assert true; emit 64;'},{'code':'emit 1; assert false;'}]}})
        analysis=add('tools/call',{'name':'aevrix_check','arguments':{'code':'assert false; emit 1/0;'}})
        bad_analysis=add('tools/call',{'name':'aevrix_check','arguments':{'code':'if false {emit missing;}'}})
        bad_analysis_args=add('tools/call',{'name':'aevrix_check','arguments':{'code':'emit 1;','budget':1}})
        builtin=add('tools/call',{'name':'aevrix_run','arguments':{'code':'fn f(n:int):int=choose(n<2,1,f(n-1)*n); emit f(5); emit clamp(150,0,100);','engine':'bytecode'}})
        builtin_bad=add('tools/call',{'name':'aevrix_check','arguments':{'code':'emit choose(true,1,\"x\");'}})
        repeat=add('tools/call',{'name':'aevrix_run','arguments':{'code':'repeat 2 {repeat 3 {emit 7;}}','engine':'bytecode'}})
        repeat_check=add('tools/call',{'name':'aevrix_check','arguments':{'code':'repeat 0 {emit missing;}'}})
        repeat_batch=add('tools/call',{'name':'aevrix_batch','arguments':{'jobs':[{'code':'repeat 2 {emit 7;}'},{'code':'emit 1; repeat 10000 {}'}]}})
        lists=add('tools/call',{'name':'aevrix_run','arguments':{'code':'fn first(xs:ints):int=at(xs,0); let xs=ints(10,20,30); emit first(xs); emit count(xs); emit xs;','engine':'bytecode'}})
        lists_check=add('tools/call',{'name':'aevrix_check','arguments':{'code':'emit at(ints(1),false);'}})
        lists_batch=add('tools/call',{'name':'aevrix_batch','arguments':{'jobs':[{'code':'emit ints(1,2);'},{'code':'emit 1; emit at(ints(),0);'}]}})
        failure=add('tools/call',{'name':'aevrix_run','arguments':{'code':'emit 1/0;'}})
        invalid=add('tools/call',{'name':'aevrix_run','arguments':{'code':'emit 1;','extra':True}})
        budget=add('tools/call',{'name':'aevrix_run','arguments':{'code':'emit 1;','budget':0}})
        unknown=add('tools/nope')
        p=subprocess.run([str(command),'--allow-emit'],input=''.join(json.dumps(x)+'\n' for x in q),text=True,capture_output=True,timeout=15)
        check(p.returncode==0 and not p.stderr,version+' clean transport')
        rows=[json.loads(x) for x in p.stdout.splitlines()];r={x['id']:x for x in rows}
        check(len(rows)==len(q)-1==len(r),version+' exact responses / no notification reply')
        check(r[early]['error']['code']==-32002,'initialization gate')
        check(r[init]['result']['protocolVersion']==('2025-11-25' if version=='unknown' else version),'negotiation')
        check(r[init]['result']['serverInfo']['version']=='0.0.21','server version')
        check(r[listing]['result']['tools'][0]['inputSchema']['additionalProperties'] is False,'tool schema')
        check(r[ping]['result']=={},'ping')
        check([x['name'] for x in r[listing]['result']['tools']]==['aevrix_run','aevrix_batch','aevrix_check'],'three tools discovered')
        br=r[batch]['result']; batch_rows=json.loads(br['content'][0]['text'])
        check(not br['isError'] and [x['sequence'] for x in batch_rows]==[1,2,3] and base64.b64decode(batch_rows[0]['output_base64'])==b'42\n' and batch_rows[1]['error'] and base64.b64decode(batch_rows[2]['output_base64'])==b'\xff\n','batch order and binary parity')
        for id in calls:check(r[id]['result']['content'][0]['text']=='42\n' and not r[id]['result']['isError'],'execution '+str(id))
        check(r[historical]['result']['content'][0]['text']=='64\napproved\n' and not r[historical]['result']['isError'],'historical alpha program')
        check(r[refused]['result']['isError'] and r[refused]['result']['content'][0]['text']=='assertion failed','assert atomic refusal')
        ar=json.loads(r[assert_batch]['result']['content'][0]['text'])
        check(base64.b64decode(ar[0]['output_base64'])==b'64\n' and ar[1]['error']=='assertion failed' and not ar[1].get('output_base64'),'assert batch atomic refusal')
        a=r[analysis]['result'];check(not a['isError'] and json.loads(a['content'][0]['text'])['required_permissions']==['emit'],'static check without execution')
        check(r[bad_analysis]['result']['isError'],'unreachable type error rejected')
        check(r[bad_analysis_args]['error']['code']==-32602,'check schema rejection')
        check(not r[builtin]['result']['isError'] and r[builtin]['result']['content'][0]['text']=='120\n100\n','historical builtins')
        check(r[builtin_bad]['result']['isError'],'choose static branch mismatch')
        check(not r[repeat]['result']['isError'] and r[repeat]['result']['content'][0]['text']=='7\n'*6,'nested repeat')
        check(r[repeat_check]['result']['isError'],'repeat static dead body rejection')
        rb=json.loads(r[repeat_batch]['result']['content'][0]['text']);check(base64.b64decode(rb[0]['output_base64'])==b'7\n'*2 and rb[1]['error']=='instruction budget exhausted' and not rb[1].get('output_base64'),'repeat batch atomic budget')
        check(not r[lists]['result']['isError'] and r[lists]['result']['content'][0]['text']=='10\n3\n[10, 20, 30]\n','historical lists')
        check(r[lists_check]['result']['isError'],'list static type refusal')
        lr=json.loads(r[lists_batch]['result']['content'][0]['text']);check(base64.b64decode(lr[0]['output_base64'])==b'[1, 2]\n' and lr[1]['error']=='list index out of bounds' and not lr[1].get('output_base64'),'list batch atomic refusal')
        check(r[failure]['result']['isError'],'program failure')
        for id in (invalid,budget):check(r[id]['error']['code']==-32602,'schema rejection')
        check(r[unknown]['error']['code']==-32601,'unknown method')
    # Independent fresh default-deny process: no launch grant, no agent-granted override.
    q=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25'}},{'jsonrpc':'2.0','method':'notifications/initialized'}]
    def request(name,args):
        i=len(q)+1
        q.append({'jsonrpc':'2.0','id':i,'method':'tools/call','params':{'name':name,'arguments':args}})
        return i
    denied=[request('aevrix_run',{'code':'if false {emit 42;}','engine':e}) for e in ('reference','bytecode','isolated-reference','isolated-bytecode')]
    pure=request('aevrix_run',{'code':'let x=1;'})
    selfgrant=request('aevrix_run',{'code':'emit 42;','allow_emit':True})
    batchdeny=request('aevrix_batch',{'jobs':[{'code':'let x=1;'},{'code':'emit 42;'}]})
    batchpure=request('aevrix_batch',{'jobs':[{'code':'let x=1;'}]})
    inspect=request('aevrix_check',{'code':'emit 1/0;'})
    p=subprocess.run([str(command)],input=''.join(json.dumps(x)+'\n' for x in q),text=True,capture_output=True,timeout=15)
    check(p.returncode==0 and not p.stderr,'default deny clean transport')
    r={x['id']:x for x in map(json.loads,p.stdout.splitlines())}
    for i in denied+[batchdeny]:
        check(r[i]['result']['isError'] and r[i]['result']['content'][0]['text']=='permission denied: emit','default denied '+str(i))
    check(not r[pure]['result']['isError'] and r[pure]['result']['content'][0]['text']=='','pure execution without grant')
    check(r[selfgrant]['error']['code']==-32602,'agent self-grant rejected')
    check(not r[batchpure]['result']['isError'] and json.loads(r[batchpure]['result']['content'][0]['text'])[0]['sequence']==1,'denied batch consumed no sequence')
    check(not r[inspect]['result']['isError'] and json.loads(r[inspect]['result']['content'][0]['text'])['required_permissions']==['emit'],'analysis allowed without grant')
    p=subprocess.run([str(command),'--unknown'],input='',text=True,capture_output=True,timeout=5)
    check(p.returncode!=0 and not p.stdout and 'unexpected arguments' in p.stderr,'unexpected launcher argument rejected')
    exe=root/'node_modules/aeverix-mcp/bin/linux-amd64/aevrix-mcp'
    altered=exe.with_suffix('.altered');altered.write_bytes(exe.read_bytes()+b'tamper');altered.chmod(0o755);altered.replace(exe)
    p=subprocess.run([str(command)],input='',text=True,capture_output=True,timeout=5)
    check(p.returncode!=0 and not p.stdout and 'integrity mismatch' in p.stderr,'tampered binary rejected')
print('TOTAL',count)
