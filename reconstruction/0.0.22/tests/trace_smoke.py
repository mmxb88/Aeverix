"""Candidate CLI trace acceptance; run after building the native CLI."""
import json
import base64
import pathlib
import subprocess
import sys

exe = sys.argv[1]
def run(src, *args):
    p = subprocess.run([exe, "-stdin", "-trace", *args], input=src.encode(), capture_output=True, timeout=10)
    return p, json.loads(p.stdout)

source = "let x = 2;\nemit x+3;"
a, ra = run(source, "-allow-emit")
b, rb = run(source, "-allow-emit", "-engine", "bytecode")
assert a.returncode == b.returncode == 0 and ra == rb
assert ra["output"] == "5\n" and ra["steps"] == len(ra["events"]) == 6
assert ra["events"][0] == {"step":1,"instruction":"let","line":1,"column":1}
p, r = run("emit 1;")
assert p.returncode != 0 and r["error"] == "permission_denied" and "output" not in r
p, r = run('emit "secret"; assert false;', "-allow-emit")
assert p.returncode != 0 and "output" not in r and b"secret" not in p.stdout
p, r = run("repeat 10000 {}", "-fuel", "10")
assert p.returncode != 0 and r["steps"] == 10
print("trace CLI smoke passed")

p, r = run(r'emit "\xff";', "-allow-emit")
assert p.returncode == 0 and "output" not in r and base64.b64decode(r["output_base64"]) == bytes([255,10])
if len(sys.argv) > 2:
    runner = str(pathlib.Path(__file__).with_name("run_wasi.mjs"))
    for engine in ("reference", "bytecode"):
        for source, fuel in [("let x=2; emit x+3;",10000), (r'emit "\xff";',10000), ("repeat 10000 {}",10000), ('emit "secret"; assert false;',10000)]:
            flags = ["-trace", "-allow-emit", "-engine", engine, "-fuel", str(fuel)]
            native = subprocess.run([exe,"-stdin",*flags],input=source.encode(),capture_output=True,timeout=10)
            wasi = subprocess.run(["node","--no-warnings",runner,sys.argv[2],*flags],input=source.encode(),capture_output=True,timeout=20)
            assert native.returncode == wasi.returncode and native.stdout == wasi.stdout, (engine,source,wasi.stderr)
            result=json.loads(wasi.stdout)
            assert result["steps"] <= fuel
    print("8 native/WASI trace comparisons passed (including 10000-event traces and raw bytes)")
