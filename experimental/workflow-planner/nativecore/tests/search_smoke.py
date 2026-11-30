#!/usr/bin/env python3
"""Compare the experimental list searches to generated C99 under two compilers."""
import pathlib
import subprocess
import sys
import tempfile

native, generator = (str(pathlib.Path(p).resolve()) for p in sys.argv[1:3])
sources = [
    'let xs=ints(6,7,6,-3); emit list_index(xs,6); emit list_frequency(xs,6);',
    'emit list_index(ints(6,7,6,-3),-3);',
    'emit list_index(ints(6,7),8); emit list_frequency(ints(6,7),8);',
    'emit list_index(ints(),1); emit list_frequency(ints(),1);',
    'emit list_index(ints(9007199254740993,9007199254740992),9007199254740992);',
    'fn f(xs:ints)->int {return list_frequency(xs,7);} emit f(ints(7,7,6));',
    'emit list_index(1,2);',
    'emit list_frequency(ints(1),true);',
    'emit list_index(ints(1));',
    'let xs=ints(' + ','.join(['1'] * 256) + '); emit list_index(xs,1); emit list_frequency(xs,1);',
]


def run(args):
    p = subprocess.run(args, capture_output=True, timeout=10)
    return p.returncode, p.stdout, p.stderr


count = 0
with tempfile.TemporaryDirectory() as directory:
    d = pathlib.Path(directory)
    for i, src in enumerate(sources):
        a, c = d / 'p.aev', d / 'p.c'
        a.write_text(src, encoding='utf-8')
        ret, code, err = run([generator, '-allow-emit', str(a)])
        assert ret == 0 and not err, (i, err)
        c.write_bytes(code)
        for cc in ('gcc', 'clang'):
            exe = d / cc
            b = run([cc, '-std=c99', '-pedantic-errors', '-Wall', '-Wextra', '-Werror', '-O1', '-fsanitize=undefined', '-fno-sanitize-recover=all', str(c), '-o', str(exe)])
            assert b == (0, b'', b''), (i, cc, b)
            for fuel in (1, 4, 7, 12, 20, 64, 10000):
                expected = run([native, '-allow-emit', '-engine', 'bytecode', '-budget', str(fuel), str(a)])
                actual = run([str(exe), str(fuel)])
                assert actual == expected, (i, cc, fuel, actual, expected)
                count += 1
        print('PASS', i, src[:80])
print(count, 'comparisons,', len(sources) * 2, 'strict sanitized builds')
