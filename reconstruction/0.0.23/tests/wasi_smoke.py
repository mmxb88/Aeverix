#!/usr/bin/env python3
"""Compare trusted native and WASI executables; enforce per-process deadline."""
import pathlib
import subprocess
import sys

native, wasm = map(lambda p: str(pathlib.Path(p).resolve()), sys.argv[1:3])
runner = str(pathlib.Path(__file__).with_name("run_wasi.mjs").resolve())
big = b'ints('+b','.join([b'1']*256)+b')'
cases = [
    ("lists historical", b'fn first(xs:ints):int=at(xs,0); let tasks=ints(10,20,30); emit first(tasks); emit count(tasks); emit tasks;',100,b"10\n3\n[10, 20, 30]\n"),
    ("lists empty", b'emit ints(); emit count(ints());',100,b"[]\n0\n"),
    ("lists max", b'emit count('+big+b');',10000,b"256\n"),
    ("lists quota", b'repeat 16 {let xs='+big+b';} emit 42;',10000,b"42\n"),
    ("lists quota refused", b'emit 9; repeat 17 {let xs='+big+b';}',10000,None),
    ("lists index", b'emit at(ints(1),-1);',100,None),
    ("lists equality", b'emit ints(1)==ints(1);',100,None),
    ("lists return", b'fn f(n:int):ints=choose(n<1,ints(7),f(n-1)); emit f(5);',100,b"[7]\n"),
    ("repeat historical", b'let tasks=3; repeat tasks {emit "Task completed";}', 100,b"Task completed\n"*3),
    ("repeat nested", b'repeat 2 {let x=3; repeat x {emit x;}}',100,b"3\n"*6),
    ("repeat zero", b'repeat 0 {emit 1/0;} emit 7;',100,b"7\n"),
    ("repeat return", b'fn f()->int {repeat 3 {repeat 2 {return 8;}} return 0;} emit f();',100,b"8\n"),
    ("repeat type", b'repeat true {}',100,None),
    ("repeat negative", b'repeat -1 {}',100,None),
    ("repeat excessive", b'repeat 10001 {}',10000,None),
    ("repeat empty budget", b'repeat 10000 {}',10000,None),
    ("repeat empty boundary", b'repeat 9998 {}',10000,b""),
    ("repeat atomic", b'emit 1; repeat 2 {assert false;}',100,None),

    ("historical factorial choose", b'fn factorial(n:int):int=choose(n<2,1,factorial(n-1)*n); emit factorial(5);', 1000, b"120\n"),
    ("builtins", 'emit min(-3,7); emit max(-3,7); emit abs(-9); emit clamp(150,0,100); emit len("Québec");'.encode(), 100, b"-3\n7\n9\n100\n7\n"),
    ("lazy choose", b'emit choose(true,42,1/0); emit choose(false,1/0,43);', 100, b"42\n43\n"),
    ("abs overflow", b'emit 1; emit abs(-9223372036854775807-1);', 100, None),
    ("clamp bounds", b'emit clamp(0,2,1);', 100, None),
    ("builtin type", b'emit min(false,1/0);', 100, None),
    ("historical expression function", b'fn f(a:int,b:int):int = a*b+10; emit f(7,6);', 100, b"52\n"),
    ("original alpha", b'let budget = 100; let cost = 12 * 3; assert cost < budget; emit budget - cost; emit "approved";', 100, b"64\napproved\n"),
    ("assert false atomic", b'emit 1; assert false;', 100, None),
    ("assert type", b'assert 1;', 100, None),
    ("assert function", b'fn f(n:int)->int {assert n>0; return n;} emit f(3);', 100, b"3\n"),
    ("hello", b'emit "hello";', 100, b"hello\n"),
    ("factorial", b'fn f(n:int)->int { if n<=1 {return 1;} return n*f(n-1); } emit f(6);', 1000, b"720\n"),
    ("mutual", b'fn even(n:int)->bool { if n==0 {return true;} return odd(n-1); } fn odd(n:int)->bool {if n==0 {return false;} return even(n-1);} emit even(8);', 1000, b"true\n"),
    ("short-circuit", b'emit false && (1/0==0); emit true || missing;', 100, b"false\ntrue\n"),
    ("scope", b'let x=3; if true { let y=5; emit y+x; } emit x;', 100, b"8\n3\n"),
    ("int64", b'emit 9223372036854775807; emit -9223372036854775807-1;', 100, b"9223372036854775807\n-9223372036854775808\n"),
    ("bytes", br'emit "\xff\x00";', 100, b"\xff\x00\n"),
    ("unicode", 'emit "Québec";'.encode(), 100, 'Québec\n'.encode()),
    ("division", b'emit 1/0;', 100, None),
    ("overflow", b'emit 9223372036854775807+1;', 100, None),
    ("atomic", b'emit 1; emit 1/0;', 100, None),
    ("type", b'fn f(a:int)->int {return a;} emit f(true);', 100, None),
    ("recursion", b'fn f()->int {return f();} emit f();', 10000, None),
    ("budget", b'emit 1+2;', 2, None),
    ("source cap", b' '*65537, 100, None),
    ("output cap", b'let x="'+b'a'*30000+b'"; emit x; emit x; emit x;', 100, None),
    ("host denied", b'emit readFile("/etc/passwd");', 100, None),
    ("syntax", b'if true { emit 1;', 100, None),
    ("budget invalid", b'emit 1;', 10001, None),
]

def run(cmd, source):
    p = subprocess.run(cmd, input=source, capture_output=True, timeout=10, check=False)
    return p.returncode, p.stdout, p.stderr

count = 0
for engine in ("reference", "bytecode"):
    for name, src, budget, expected in cases:
        args = ["-allow-emit", "-engine", engine, "-budget", str(budget)]
        a = run([native, "-stdin", *args], src)
        b = run(["node", "--no-warnings", runner, wasm, *args], src)
        assert a == b, (engine, name, a, b)
        if expected is None:
            assert b[0] == 1 and b[1] == b"" and b[2], (engine, name, b)
        else:
            assert b == (0, expected, b""), (engine, name, b)
        print(f"PASS {engine}: {name}")
        count += 1
print(f"{count} native/WASI parity checks passed")
