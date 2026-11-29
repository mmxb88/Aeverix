"""Differential direct C99 tests with strict GCC/Clang and UBSan."""
import concurrent.futures, pathlib, random, subprocess, sys, tempfile
cli, compiler = map(lambda p: str(pathlib.Path(p).resolve()), sys.argv[1:3])
ccs=sys.argv[3:] or ['gcc','clang']
cases=[('',10000,65536),('let x=2; emit x+3; emit false;',10000,65536),('emit choose(true,42,1/0); emit false && (1/0==0); emit true || (1/0==0);',10000,65536),('let x=2; repeat x { if x==2 { emit x; } else { emit 0; } }',10000,65536),('repeat 0 { emit 1/0; } emit 2;',10000,65536),('emit 1; assert false;',10000,65536),('repeat 10000 {}',10000,65536),('repeat -1 {}',10000,65536),('repeat 10001 {}',10000,65536),('emit -9223372036854775807-1;',10000,21),('emit -9223372036854775807-1;',10000,20),('emit false; emit true;',10000,11),('emit false; emit true;',10000,10),('emit 0;',10000,2),('emit 0;',10000,1),('emit 7; repeat 3 {emit 0;}',7,65536),('emit 7; repeat 3 {emit 0;}',12,65536),('emit 7; repeat 3 {emit 0;}',13,65536),('repeat 3000 {emit 0;}',10000,6000),('repeat 3000 {emit 0;}',10000,5999),('let a=true; emit !a; emit a==false;',10000,65536),('let a=3; if false {let b=1; emit b;} else {let b=2; emit b;} emit a;',10000,65536)]
nums=[-2**63,-2**63+1,-3037000500,-2,-1,0,1,2,3037000500,2**63-1]
def literal(x):return '(-9223372036854775807-1)' if x==-2**63 else f'({x})'
cases += [('let Québec=7; emit Québec;',10000,65536),('emit -(-9223372036854775807-1);',10000,65536),('let x=7; repeat 2 {repeat 3 {emit x;}}',10000,65536),('let a=1;',2,0),('emit 1;',10000,0)]
def valid(op,a,b):
 if op=='/':return b!=0 and not (a==-2**63 and b==-1)
 if op=='%':return b!=0
 if op in ('+','-','*'):
  x={'+':lambda:a+b,'-':lambda:a-b,'*':lambda:a*b}[op]()
  return -2**63<=x<2**63
 return True
# Group successful expressions, but each failure needs its own executable.
for op in ['+','-','*','/','%','<','<=','>','>=','==','!=']:
 good=[]
 for a in nums:
  for b in nums:
   s=f'emit {literal(a)} {op} {literal(b)};'
   if valid(op,a,b):good.append(s)
   else:cases.append((s,10000,65536))
 cases.append((' '.join(good),10000,65536))
rng=random.Random(270);good=[]
for _ in range(60):
 a,b=(rng.randrange(-2**63,2**63) for _ in range(2));op=rng.choice(['+','-','*','/','%']);s=f'emit {literal(a)} {op} {literal(b)};'
 if valid(op,a,b):good.append(s)
 else:cases.append((s,10000,65536))
cases.append((' '.join(good),10000,65536))
def run(args):return subprocess.run(args,capture_output=True,timeout=30)
def triple(r):return r.returncode,r.stdout,r.stderr
def check(item):
 i,(src,fuel,cap)=item
 with tempfile.TemporaryDirectory() as d:
  d=pathlib.Path(d);a=d/'p.aev';c=d/'p.c';a.write_text(src)
  flags=['-allow-emit','-fuel',str(fuel),'-output-bytes',str(cap)]
  gen=run([compiler,'-direct',*flags,str(a)]);assert gen.returncode==0,(src,gen.stderr)
  assert not gen.stderr and b'OP_TICK' not in gen.stdout
  if i<27: assert gen.stdout==run([compiler,'-direct',*flags,str(a)]).stdout
  c.write_bytes(gen.stdout)
  ref=[run([cli,'-engine',engine,*flags,str(a)]) for engine in ('reference','bytecode')]
  assert triple(ref[0])==triple(ref[1]),(src,ref)
  for cc in ccs:
   exe=d/'exe';r=run([cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-O1','-fsanitize=undefined','-fno-sanitize-recover=all',str(c),'-o',str(exe)])
   assert triple(r)==(0,b'',b''),(src,cc,r.stderr)
   out=run([str(exe)]);assert triple(out)==triple(ref[0]),(src,cc,triple(out),triple(ref[0]))
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:list(pool.map(check,enumerate(cases)))
with tempfile.TemporaryDirectory() as d:
 a=pathlib.Path(d)/'p.aev'
 for src,flags in [('emit 1;',[]),('emit "x";',['-allow-emit']),('emit ints(1);',['-allow-emit']),('fn f(x:int):int=x; emit f(1);',['-allow-emit']),('emit abs(1);',['-allow-emit']),('emit 1+false;',['-allow-emit']),('emit 1',['-allow-emit']),('if false {emit "x";}',['-allow-emit']),('emit 1;',['-allow-emit','-fuel','0'])]:
  a.write_text(src);r=run([compiler,'-direct',*flags,str(a)]);assert r.returncode and not r.stdout,(src,r)
print(f'{len(cases)} source cases; {len(cases)*len(ccs)} strict sanitized builds and {len(cases)*len(ccs)*2} engine comparisons; 1160 arithmetic boundary/random expressions; 27 deterministic builds; 9 refusals')
