'use strict';
// Local known-answer smoke for the pinned 0.0.29 launcher. No network requests.
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const { resolve } = require('node:path');
const launcher = resolve(process.argv[2] || 'node_modules/aeverix-mcp/launcher.cjs');
let passed = 0;
function check(label, predicate) {
  assert.ok(predicate, label); passed++; console.log(`PASS ${label}`);
}
function session(grant, calls) {
  const rows = [
    {jsonrpc:'2.0',id:1,method:'initialize',params:{protocolVersion:'2025-11-25',capabilities:{},clientInfo:{name:'aevrix-quickstart',version:'1'}}},
    {jsonrpc:'2.0',method:'notifications/initialized'},
    {jsonrpc:'2.0',id:2,method:'tools/list'},
    ...calls.map(([name, args], i) => ({jsonrpc:'2.0',id:i+3,method:'tools/call',params:{name,arguments:args}}))
  ];
  const p = spawnSync(process.execPath, [launcher,...(grant?['--allow-emit']:[])], {
    input:rows.map(x=>JSON.stringify(x)).join('\n')+'\n',encoding:'utf8',timeout:15000,maxBuffer:4*1024*1024
  });
  check('clean stdio', !p.error && p.status===0 && !p.stderr);
  const responses = p.stdout.trim().split('\n').map(JSON.parse);
  const byId = new Map(responses.map(x=>[x.id,x]));
  check('one response per request', responses.length===rows.length-1 && byId.size===responses.length && rows.filter(x=>x.id).every(x=>byId.has(x.id)));
  const init = byId.get(1).result;
  check('version 0.0.29', init.serverInfo.version==='0.0.29' && init.protocolVersion==='2025-11-25');
  check('three tools', byId.get(2).result.tools.map(t=>t.name).sort().join(',')==='aevrix_batch,aevrix_check,aevrix_run');
  return byId;
}
const code = 'emit 6 * 7;';
const deny = session(false,[['aevrix_check',{code:'emit 1/0;'}],['aevrix_run',{code}],['aevrix_run',{code,allow_emit:true}]]);
check('static analysis does not run division', !deny.get(3).result.isError && JSON.parse(deny.get(3).result.content[0].text).required_permissions.includes('emit'));
check('default deny', deny.get(4).result.isError && deny.get(4).result.content[0].text==='permission denied: emit');
check('tool cannot grant permission', deny.get(5).error.code===-32602);
const run = session(true,[
  ['aevrix_run',{code,engine:'auto'}],
  ['aevrix_run',{code:'emit 9223372036854775807; emit ints(10,20,30); emit true;',engine:'auto',format:'structured'}],
  ['aevrix_run',{code:'repeat 2 {emit 7;}',engine:'auto'}],
  ['aevrix_batch',{jobs:[{code},{code:'emit 1; assert false;'}]}],
  ['aevrix_run',{code:'emit 1; assert false;',format:'structured'}]
]);
check('known answer 42', !run.get(3).result.isError && run.get(3).result.content[0].text==='42\n');
const structured = run.get(4).result;
check('typed schema and exact int64', !structured.isError && structured.structuredContent.schema==='aevrix.result.v1' && BigInt(structured.structuredContent.values[0].int)===9223372036854775807n);
check('typed lists and booleans', JSON.stringify(structured.structuredContent.values.slice(1))===JSON.stringify([{type:'ints',ints:['10','20','30']},{type:'bool',bool:true}]));
check('structured and text equivalent', JSON.stringify(JSON.parse(structured.content[0].text))===JSON.stringify(structured.structuredContent));
check('automatic repeat', !run.get(5).result.isError && run.get(5).result.content[0].text==='7\n7\n');
const batch = JSON.parse(run.get(6).result.content[0].text);
check('ordered batch', !run.get(6).result.isError && batch.length===2 && batch[0].sequence===1 && batch[1].sequence===2 && Buffer.from(batch[0].output_base64,'base64').toString()==='42\n');
check('failed batch item has no output', batch[1].error==='assertion failed' && !batch[1].output_base64);
check('atomic structured error', run.get(7).result.isError && !Object.hasOwn(run.get(7).result.structuredContent,'values'));
console.log(`${passed} quickstart checks passed`);
