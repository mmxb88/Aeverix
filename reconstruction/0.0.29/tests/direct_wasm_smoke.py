"""Differential direct WASM tests; no WASI or host imports."""
import json, pathlib, random, subprocess, sys, tempfile
cli, compiler = map(lambda x: str(pathlib.Path(x).resolve()), sys.argv[1:3])
node = r'''
const fs=require('fs'); const paths=JSON.parse(fs.readFileSync(0,'utf8'));
const out=paths.map(path=>{
 const m=new WebAssembly.Module(fs.readFileSync(path));
 if(WebAssembly.Module.imports(m).length)throw Error('imports');
 const e=new WebAssembly.Instance(m).exports;
 if(Object.keys(e).sort().join(',')!=='count,kind,run,steps,value')throw Error('ABI');
 const reject=i=>{for(const f of [e.kind,e.value]){let trapped=false;try{f(i)}catch(err){trapped=err instanceof WebAssembly.RuntimeError}if(!trapped)throw Error('getter bounds');}};
 reject(0);reject(-1);
 function run(){try{let n=e.run();if(n!==e.count())throw Error('count');let v=[];for(let i=0;i<n;i++){let k=e.kind(i),x=e.value(i);if(k!==1&&k!==2)throw Error('kind');if(k===2&&x!==0n&&x!==1n)throw Error('bool');v.push(k===1?{type:'int',int:String(x)}:{type:'bool',bool:x===1n});}reject(n);reject(-1);return {status:'ok',steps:e.steps(),values:v};}catch(err){if(!(err instanceof WebAssembly.RuntimeError))throw err;if(e.count()||e.steps())throw Error('partial state');reject(0);return {status:'error',steps:0};}}
 let a=run(),b=run();if(JSON.stringify(a)!==JSON.stringify(b))throw Error('rerun');return a;
}); console.log(JSON.stringify(out));
'''
cases=[('',10000,65536),('let x=2; emit x+3; emit false;',10000,65536),('emit choose(true,42,1/0); emit false && (1/0==0); emit true || (1/0==0);',10000,65536),('let x=2; repeat x { if x==2 { emit x; } else { emit 0; } }',10000,65536),('repeat 0 { emit 1/0; } emit 2;',10000,65536),('emit 1; assert false;',10000,65536),('repeat 10000 {}',10000,65536),('repeat -1 {}',10000,65536),('repeat 10001 {}',10000,65536),('emit -9223372036854775807-1;',10000,21),('emit -9223372036854775807-1;',10000,20),('emit false; emit true;',10000,11),('emit false; emit true;',10000,10),('emit 0;',10000,2),('emit 0;',10000,1),('emit 7; repeat 3 {emit 0;}',7,65536),('emit 7; repeat 3 {emit 0;}',12,65536),('emit 7; repeat 3 {emit 0;}',13,65536),('repeat 3000 {emit 0;}',10000,6000),('repeat 3000 {emit 0;}',10000,5999),('let a=true; emit !a; emit a==false;',10000,65536),('let a=3; if false {let b=1; emit b;} else {let b=2; emit b;} emit a;',10000,65536)]
nums=[-2**63,-2**63+1,-3037000500,-2,-1,0,1,2,3037000500,2**63-1]
def literal(x):return '(-9223372036854775807-1)' if x==-2**63 else f'({x})'
# Boundary matrix and seeded random operands, independent reference execution.
for op in ['+','-','*','/','%','<','<=','>','>=','==','!=']:
 for a,b in [(x,y) for x in nums for y in nums if x in (-2**63,-1,0,2**63-1) or y in (-2**63,-1,0,2**63-1)]:
  cases.append((f'emit {literal(a)} {op} {literal(b)};',10000,65536))
rng=random.Random(260)
for _ in range(50):
 a,b=(rng.randrange(-2**63,2**63) for _ in range(2));op=rng.choice(['+','-','*','/','%']);cases.append((f'emit {literal(a)} {op} {literal(b)};',10000,65536))
with tempfile.TemporaryDirectory() as d:
 d=pathlib.Path(d);src=d/'source.aev'; paths=[];expected=[]
 for i,(code,fuel,cap) in enumerate(cases):
  src.write_text(code); flags=['-allow-emit','-fuel',str(fuel),'-output-bytes',str(cap)]
  m=subprocess.run([compiler,*flags,str(src)],capture_output=True,check=True,timeout=10).stdout
  if i<22: assert m==subprocess.run([compiler,*flags,str(src)],capture_output=True,check=True,timeout=10).stdout
  path=d/f'{i}.wasm';path.write_bytes(m);paths.append(str(path))
  rs=[]
  for engine in ('reference','bytecode'):
   p=subprocess.run([cli,'-json','-engine',engine,*flags,str(src)],capture_output=True,timeout=10)
   r=json.loads(p.stdout); assert p.returncode==(0 if r['status']=='ok' else 1)
   r.pop('schema');r.pop('error',None);rs.append(r)
  assert rs[0]==rs[1],(code,rs);expected.append(rs[0])
 actual=json.loads(subprocess.run(['node','-e',node],input=json.dumps(paths).encode(),capture_output=True,check=True,timeout=60).stdout)
 for case,a,b in zip(cases,actual,expected):assert a==b,(case,a,b)
 for code,flags in [('emit 1;',[]),('emit "text";',['-allow-emit']),('emit ints(1);',['-allow-emit']),('fn f(x:int):int=x; emit f(1);',['-allow-emit']),('emit min(1,2);',['-allow-emit']),('emit 1+true;',['-allow-emit']),('emit 1',['-allow-emit']),('emit 1;',['-allow-emit','-fuel','0']),('if false { emit "x"; }',['-allow-emit'])]:
  src.write_text(code);p=subprocess.run([compiler,*flags,str(src)],capture_output=True,timeout=10);assert p.returncode and not p.stdout,(code,p)
 print(f'{len(cases)} direct WASM cases vs both Go engines; repeat-run, bounds, atomicity; 22 deterministic builds; 9 compile refusals')
 print('example bytes',pathlib.Path(paths[1]).stat().st_size)
