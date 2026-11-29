"""Native/WASI structured wire compatibility and refusal checks."""
import json, pathlib, subprocess, sys
cli, wasm = (str(pathlib.Path(p).resolve()) for p in sys.argv[1:3])
runner = str(pathlib.Path(__file__).with_name('run_wasi.mjs'))
count = 0
for engine in ('reference','bytecode'):
    for src, flags, status in [
        ('emit 9223372036854775807; emit -9223372036854775807-1;', ['-allow-emit'],0),
        ('emit false; emit "false"; emit ints(); emit ints(1,2);', ['-allow-emit'],0),
        (r'emit "\xff"; emit "é";', ['-allow-emit'],0),
        ('let x=1;', [],0), ('emit 1;', [],1),
        ('emit "secret"; assert false;', ['-allow-emit'],1),
        ('repeat 10000 {}', ['-fuel','100'],1),
        ('repeat 3000 { emit 1; }', ['-allow-emit'],0),
        ('repeat 1250 { emit "' + r'\x01'*200 + '"; }', ['-allow-emit','-output-bytes','262144'],0),
        ('emit 42;', ['-allow-emit','-output-bytes','2'],1),
        ('emit ints(1);', ['-allow-emit','-list-elements','0'],1),
    ]:
        args=['-json','-engine',engine,*flags]
        n=subprocess.run([cli,'-stdin',*args],input=src.encode(),capture_output=True,timeout=20)
        w=subprocess.run(['node','--no-warnings',runner,wasm,*args],input=src.encode(),capture_output=True,timeout=20)
        assert n.returncode==w.returncode==status and n.stdout==w.stdout,(engine,src[:100],n.stderr,w.stderr)
        result=json.loads(n.stdout)
        assert result['schema']=='aevrix.result.v1'
        if status: assert 'values' not in result and result['steps']==0 and b'secret' not in n.stdout
        else: assert isinstance(result['values'],list)
        if src.startswith('emit 922337'): assert [v['int'] for v in result['values']]==['9223372036854775807','-9223372036854775808']
        if src.startswith('repeat 3000'): assert len(result['values'])==3000
        if src.startswith('repeat 1250'): assert len(result['values'])==1250 and len(n.stdout)>262144
        count+=1
for flag in ('-trace','-check','-diagnose','-version','-engine=isolated-bytecode'):
    p=subprocess.run([cli,'-stdin','-json',flag],input=b'emit 1;',capture_output=True,timeout=5)
    assert p.returncode!=0 and not p.stdout
    count+=1
print(f'{count} structured native/WASI and CLI assertions passed')
