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
        failure=add('tools/call',{'name':'aevrix_run','arguments':{'code':'emit 1/0;'}})
        invalid=add('tools/call',{'name':'aevrix_run','arguments':{'code':'emit 1;','extra':True}})
        budget=add('tools/call',{'name':'aevrix_run','arguments':{'code':'emit 1;','budget':0}})
        unknown=add('tools/nope')
        p=subprocess.run([str(command)],input=''.join(json.dumps(x)+'\n' for x in q),text=True,capture_output=True,timeout=15)
        check(p.returncode==0 and not p.stderr,version+' clean transport')
        rows=[json.loads(x) for x in p.stdout.splitlines()];r={x['id']:x for x in rows}
        check(len(rows)==len(q)-1==len(r),version+' exact responses / no notification reply')
        check(r[early]['error']['code']==-32002,'initialization gate')
        check(r[init]['result']['protocolVersion']==('2025-11-25' if version=='unknown' else version),'negotiation')
        check(r[init]['result']['serverInfo']['version']=='0.0.11','server version')
        check(r[listing]['result']['tools'][0]['inputSchema']['additionalProperties'] is False,'tool schema')
        check(r[ping]['result']=={},'ping')
        check([x['name'] for x in r[listing]['result']['tools']]==['aevrix_run','aevrix_batch'],'both tools discovered')
        br=r[batch]['result']; batch_rows=json.loads(br['content'][0]['text'])
        check(not br['isError'] and [x['sequence'] for x in batch_rows]==[1,2,3] and base64.b64decode(batch_rows[0]['output_base64'])==b'42\n' and batch_rows[1]['error'] and base64.b64decode(batch_rows[2]['output_base64'])==b'\xff\n','batch order and binary parity')
        for id in calls:check(r[id]['result']['content'][0]['text']=='42\n' and not r[id]['result']['isError'],'execution '+str(id))
        check(r[failure]['result']['isError'],'program failure')
        for id in (invalid,budget):check(r[id]['error']['code']==-32602,'schema rejection')
        check(r[unknown]['error']['code']==-32601,'unknown method')
    exe=root/'node_modules/aeverix-mcp/bin/linux-amd64/aevrix-mcp'
    altered=exe.with_suffix('.altered');altered.write_bytes(exe.read_bytes()+b'tamper');altered.chmod(0o755);altered.replace(exe)
    p=subprocess.run([str(command)],input='',text=True,capture_output=True,timeout=5)
    check(p.returncode!=0 and not p.stdout and 'integrity mismatch' in p.stderr,'tampered binary rejected')
print('TOTAL',count)
