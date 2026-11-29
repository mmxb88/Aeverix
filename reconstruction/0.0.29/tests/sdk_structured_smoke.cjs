'use strict';
const assert=require('node:assert/strict');
const {Client,AevrixError}=require('../sdk/javascript/index.cjs');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const c=new Client(process.argv[2]); let n=0; function check(fn){fn();n++;}
for(const engine of ['reference','bytecode','auto']){
 const opts={engine,allowEmit:true,timeoutMs:1000};
 const report=c.runStructured('emit 9223372036854775807; emit -9223372036854775807-1; emit false; emit true; emit "é"; emit "\\xff"; emit ints(1,-2); emit ints(); emit "";',opts);
 check(()=>assert.deepEqual(report.values,[9223372036854775807n,-9223372036854775808n,false,true,'é',Buffer.from([255]),[1n,-2n],[],'']));
 check(()=>assert.ok(report.steps>0));
 check(()=>assert.deepEqual(c.runValues('',{engine}),[]));
 check(()=>assert.deepEqual(c.runValues('emit 42;',{...opts,outputBytes:3}),[42n]));
 check(()=>assert.deepEqual(c.run('emit 42;',opts),Buffer.from('42\n')));
 for(const [code,opt] of [['emit 1;',{}],['emit 1; assert false;',opts],['emit 1;',{...opts,budget:1}],['emit 42;',{...opts,outputBytes:2}],['emit ints(1);',{...opts,listElements:0}]]) check(()=>assert.throws(()=>c.runValues(code,{...opt,engine}),AevrixError));
 for(const timeoutMs of [true,-1,60001]) check(()=>assert.throws(()=>c.runValues('',{engine,timeoutMs}),TypeError));
 const large=c.runValues('repeat 3000 { emit ""; }',opts);check(()=>assert.deepEqual(large,Array(3000).fill('')));large[0]='changed';check(()=>assert.deepEqual(c.runValues('emit "";',opts),['']));
}
check(()=>assert.throws(()=>c.runValues('',{engine:'isolated-bytecode'}),TypeError));
const d=fs.mkdtempSync(path.join(os.tmpdir(),'aevrix-structured-'));
try {
 const fake=path.join(d,'fake'),data=path.join(d,'data');fs.writeFileSync(fake,'#!/bin/sh\ncat "$(dirname "$0")/data"\n',{mode:0o700});const f=new Client(fake);
 const valid={schema:'aevrix.result.v1',status:'ok',steps:2,values:[{type:'int',int:'1'}]};
 const bad=[Buffer.from([255]),'not JSON',' '.repeat(4*1024*1024+1)];
 for(const v of [{type:'int',int:'9223372036854775808'},{type:'int',int:'-0'},{type:'int',int:'1\n'},{type:'int',int:1},{type:'bool',bool:1},{type:'string',string:'\ud800'},{type:'string',string_base64:'/x=='},{type:'ints',ints:['1','x']},{type:'other',int:'1'},{type:'int',int:'1',bool:true}]) bad.push(JSON.stringify({...valid,values:[v]}));
 for(const v of [{steps:10001},{steps:true},{status:'error'},{schema:'unknown'},{extra:1}]) bad.push(JSON.stringify({...valid,...v}));
 for(const raw of bad){fs.writeFileSync(data,raw);check(()=>assert.throws(()=>f.runValues(''),AevrixError));}
 fs.writeFileSync(data,JSON.stringify(valid));check(()=>assert.deepEqual(f.runValues(''),[1n]));
 const slow=path.join(d,'slow');fs.writeFileSync(slow,'#!/bin/sh\nexec /bin/sleep 3\n',{mode:0o700});check(()=>assert.throws(()=>new Client(slow,{timeoutMs:50}).runValues(''),AevrixError));
} finally {fs.rmSync(d,{recursive:true,force:true});}
console.log(`${n} structured Node SDK assertions passed`);
