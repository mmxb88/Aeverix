"""Candidate CLI trace acceptance; run after building the native CLI."""
import json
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
