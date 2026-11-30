const assert=require('node:assert/strict');
const {Client,AevrixError}=require('../sdk/javascript/index.cjs');
const c=new Client(process.argv[2]);let n=0;
function check(fn){fn();n++;}
for(const engine of ['reference','bytecode','auto','isolated-reference','isolated-bytecode']){
 for(const [code,out] of [['emit 6*7;',Buffer.from('42\n')],['emit "\\xff";',Buffer.from([255,10])],['emit "é";',Buffer.from('é\n')],['fn f(n:int)->int { if n <= 1 { return 1; } return n*f(n-1); } emit f(6);',Buffer.from('720\n')],['let a=1;',Buffer.alloc(0)],['emit ints(1,2);',Buffer.from('[1, 2]\n')]]) check(()=>assert.deepEqual(c.run(code,{engine,allowEmit:true}),out));
 for(const [code,budget] of [['emit 1/0;',100],['emit 1;',1],['emit 9223372036854775807+1;',100],['emit readFile("x");',100],['emit at(ints(),0);',100]]) check(()=>assert.throws(()=>c.run(code,{engine,budget,allowEmit:true}),AevrixError));
}
for(const [code,opts] of [['x'.repeat(65537),{}],['é'.repeat(32769),{}],['\ud800',{}],['emit 1;',{budget:true}],['emit 1;',{budget:0}],['emit 1;',{budget:10001}],['emit 1;',{engine:'bad'}],[null,{}]]) check(()=>assert.throws(()=>c.run(code,opts),TypeError));
const fs=require('node:fs'), os=require('node:os'), path=require('node:path');
const d=fs.mkdtempSync(path.join(os.tmpdir(),'aevrix-sdk-'));
try { const slow=path.join(d,'slow');fs.writeFileSync(slow,'#!/bin/sh\nexec /bin/sleep 3\n',{mode:0o700});check(()=>assert.throws(()=>new Client(slow,{timeoutMs:50}).run('emit 1;'),AevrixError)); } finally {fs.rmSync(d,{recursive:true,force:true});}
check(()=>assert.throws(()=>c.run('emit 42;'),/permission denied/));
check(()=>assert.throws(()=>c.run('emit 42;',{allowEmit:1}),TypeError));
check(()=>assert.deepEqual(c.run('let x=1;'),Buffer.alloc(0)));
for(const engine of ['reference','bytecode','auto','isolated-reference','isolated-bytecode']){
 check(()=>assert.deepEqual(c.run('emit 42;',{engine,allowEmit:true,outputBytes:3,listElements:0}),Buffer.from('42\n')));
 check(()=>assert.throws(()=>c.run('emit 42;',{engine,allowEmit:true,outputBytes:2}),/output limit/));
 check(()=>assert.throws(()=>c.run('let x=ints(1);',{engine,listElements:0}),/list element budget exhausted/));
}
for(const opts of [{outputBytes:65537},{listElements:4097},{outputBytes:false}]) check(()=>assert.throws(()=>c.run('let x=1;',opts),TypeError));
console.log(`${n} Node SDK assertions passed`);
