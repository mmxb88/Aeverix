#!/usr/bin/env python3
"""Strict C99 differential tests; local only."""
import concurrent.futures
import pathlib
import random
import subprocess
import sys
import tempfile
native, generator = [str(pathlib.Path(p).resolve()) for p in sys.argv[1:3]]
compilers = sys.argv[3:] or ['gcc', 'clang']
big = 'ints('+','.join(['1']*256)+')'
cases = [
 ('lists historical','fn first(xs:ints):int=at(xs,0); let tasks=ints(10,20,30); emit first(tasks); emit count(tasks); emit tasks;'),
 ('lists empty','emit ints(); emit count(ints());'),
 ('lists extremes','emit ints(-9223372036854775807-1,9223372036854775807);'),
 ('lists return','fn f(n:int):ints=choose(n<1,ints(7),f(n-1)); emit f(5);'),
 ('lists max','emit count('+big+');'),
 ('lists max refused','emit ints('+','.join(['1']*257)+');'),
 ('lists quota','repeat 16 {let xs='+big+';} emit 42;'),
 ('lists quota refused','emit 9; repeat 17 {let xs='+big+';}'),
 ('lists index','emit at(ints(1),-1);'),
 ('lists wrong arg','emit at(1,1/0);'),
 ('lists comparison','emit ints(1)==ints(1);'),
 ('lists output limit','let xs='+big+'; repeat 100 {emit xs;}'),
 ('repeat historical','let tasks=3; repeat tasks {emit "Task completed";}'),
 ('repeat nested','repeat 2 {let x=3; repeat x {emit x;}}'),
 ('repeat zero','repeat 0 {emit 1/0;} emit 7;'),
 ('repeat once','fn iterations()->int {emit 9;return 2;} repeat iterations() {emit 1;}'),
 ('repeat return','fn f()->int {repeat 3 {repeat 2 {return 8;}} return 0;} emit f();'),
 ('repeat type','repeat true {}'), ('repeat negative','repeat -1 {}'),
 ('repeat excessive','repeat 10001 {}'), ('repeat empty budget','repeat 10000 {}'),
 ('repeat empty boundary','repeat 9998 {}'), ('repeat nested budget','repeat 100 {repeat 100 {}}'),
 ('repeat atomic','emit 1; repeat 2 {assert false;}'),
 ('repeat scope','repeat 2 {let x=3;} emit x;'),
 ('repeat reserved','let repeat=1;'), ('repeat depth','repeat 1 {'*64+'}'*64),
 ('repeat syntax','repeat 1 {'),

 ('historical factorial choose','fn factorial(n:int):int=choose(n<2,1,factorial(n-1)*n); emit factorial(5);'),
 ('builtins','emit min(-3,7); emit max(-3,7); emit abs(-9); emit clamp(150,0,100); emit len("Québec");'),
 ('lazy choose','emit choose(true,42,1/0); emit choose(false,1/0,43);'),
 ('choose nested','emit choose(false,true,choose(true,false,true)); emit choose(true,"a","b");'),
 ('abs overflow','emit 1; emit abs(-9223372036854775807-1);'),
 ('clamp bounds','emit clamp(0,2,1);'),
 ('builtin types','emit min(false,1/0);'),
 ('choose type','emit choose(1,2,3);'),
 ('choose arity','emit choose(true,1);'),
 ('builtin reserved','let min=1;'),
 ('len bytes',r'emit len("\xff\x00"); emit len("");'),
 ('historical expression function','fn f(a:int,b:int):int = a*b+10; emit f(7,6);'),
 ('original alpha','let budget = 100; let cost = 12 * 3; assert cost < budget; emit budget - cost; emit "approved";'),
 ('assert false atomic','emit 1; assert false;'), ('assert type','assert 1;'),
 ('assert function','fn f(n:int)->int {assert n>0; return n;} emit f(3);'),
 ('assert lazy','if false {assert 1;} assert true || missing;'),
 ('assert reserved','let assert=1;'), ('assert syntax','assert ;'),
 ('empty', ''), ('hello','emit "hello";'),
 ('factorial','fn f(n:int)->int {if n<=1 {return 1;} return n*f(n-1);} emit f(6);'),
 ('mutual','fn e(n:int)->bool {if n==0 {return true;} return o(n-1);} fn o(n:int)->bool {if n==0 {return false;} return e(n-1);} emit e(8);'),
 ('nested calls','fn f(a:int,b:int)->int {return a+b;} emit f(f(1,2),f(3,4));'),
 ('scope','let x=3; if true {let y=4; emit x+y;} emit x;'),
 ('scope refusal','if true {let x=2;} emit x;'),
 ('duplicate','let x=1; if true {let x=2;}'),
 ('type','fn f(a:int)->int {return a;} emit f(true);'),
 ('return type','fn f()->int {return "x";} emit f();'),
 ('return missing','fn f()->int {let x=1;} emit f();'),
 ('return scope','fn f()->int {if true {return 4;} return 3;} emit f();'),
 ('arity','fn f(a:int)->int {return a;} emit f();'),
 ('global denied','let x=1; fn f()->int {return x;} emit f();'),
 ('recursion','fn f()->int {return f();} emit f();'),
 ('short circuit','emit false && missing; emit true || (1/0==0);'),
 ('unreachable trap','if false {emit os.Exit(0);} emit 7;'),
 ('atomic failure','emit 1; emit 1/0;'),
 ('overflow','emit 9223372036854775807+1;'),
 ('underflow','emit (-9223372036854775807-1)-1;'),
 ('min division','emit (-9223372036854775807-1)/(-1);'),
 ('min remainder','emit (-9223372036854775807-1)%(-1);'),
 ('min negate','emit -(-9223372036854775807-1);'),
 ('min product','emit (-9223372036854775807-1)*(-1);'),
 ('negative multiply','emit -3037000500 * -3037000500;'),
 ('signed division','emit -7/3; emit -7%3; emit 7/-3;'),
 ('binary',r'emit "\xff\x00"; emit "a\x00b" == "a\x00c";'),
 ('unicode','let Québec=7; emit Québec; emit "Québec";'),
 ('escape injection',r'emit "\"; #include <stdio.h> ??/ %s \\ \n";'),
 ('mixed equality','emit true==1; emit "1"!=1; emit "a"=="a";'),
 ('long output','let x="'+'a'*30000+'"; emit x; emit x; emit x;'),
 ('large literal','emit "'+'b'*30000+'";'),
 ('host denied','emit readFile("/etc/passwd");'),
 ('syntax','if true {emit 1;'), ('source cap',' '*65537),
 ('reserved','let true=4;'),
 ('arg evaluation order','fn f(a:int,b:int)->int {return a+b;} emit f(false,1/0);'),
 ('invalid condition','if 1 {emit 2;}'),
 ('literal overflow','emit 9223372036854775808;'),
 ('duplicate fn','fn f()->int {return 1;} fn f()->int {return 2;}'),
]
rng=random.Random(733)
for i in range(20):
    a,b,c=[rng.randint(-10**10,10**10) for _ in range(3)]
    cases.append((f'generated {i}', f'let a=({a})*({b}); emit a+({c});'))
def run(args):
    p=subprocess.run(args,capture_output=True,timeout=15,check=False)
    return p.returncode,p.stdout,p.stderr
def check(case):
    name,src=case
    with tempfile.TemporaryDirectory() as d:
        d=pathlib.Path(d); a=d/'p.aev'; c=d/'p.c'; a.write_text(src,encoding='utf-8')
        gen=run([generator,'-allow-emit',str(a)])
        if gen[0]:
            expected=run([native,'-allow-emit','-engine','bytecode',str(a)])
            assert gen==expected,(name,gen,expected)
            return name,1,0
        assert gen[2]==b'', (name,gen[2]); assert gen==run([generator,'-allow-emit',str(a)]),name
        c.write_bytes(gen[1]); n=0
        budgets=[1,20,10000,10001]
        expected={b:run([native,'-allow-emit','-engine','bytecode','-budget',str(b),str(a)]) for b in budgets}
        for cc in compilers:
            exe=d/(cc+'-test')
            build=run([cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-O1','-fsanitize=undefined','-fno-sanitize-recover=all',str(c),'-o',str(exe)])
            assert build==(0,b'',b''),(cc,name,build)
            for budget in budgets:
                actual=run([str(exe),str(budget)])
                assert actual==expected[budget],(cc,name,budget,actual,expected[budget])
                n+=1
        return name,n,len(compilers)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    results=list(pool.map(check,cases))
for name,n,k in results: print(f'PASS {name}: {n} comparisons, {k} builds')
print(f'{sum(r[1] for r in results)} comparisons; {sum(r[2] for r in results)} strict sanitized builds; {len(results)} source cases')
