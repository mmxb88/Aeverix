import importlib.util,json,sys
from pathlib import Path
import types
m=types.ModuleType("matrix")
f=Path("/var/lib/aevrix-pc-d95a176ebcac/matrix.py")
raw=f.read_text()
assert raw.count('"/usr/bin/time"')==1
exec(compile(raw.replace('"/usr/bin/time"','"/var/lib/aevrix-pc-ca7ba3fd3fa0/mcp-time.py"'),str(f),"exec"),m.__dict__)
o=Path(sys.argv[1]); rows=[]
ref=json.loads((o.parent/"mcp-caps-8-16-r2/results.json").read_text())["runs"]
assert len(ref)==30
digests={(r["workload_sha256"],r["result_sha256"]) for r in ref}
assert len(digests)==1
expected=digests.pop()
cg=m.envcg()
def counters():
 result={}
 for name in ("cpu.stat","memory.events"):
  result.update({name+":"+k:int(v) for k,v in map(str.split,(cg/name).read_text().splitlines())})
 return result
for i in range(15):
 for w in ((2,4) if i%2==0 else (4,2)):
  for n in ((8,16) if (i+(w==4))%2==0 else (16,8)):
   a=counters()
   try:
    r=m.run(o/f"mcp-{n}",o,f"p{i:02d}-w{w}-c{n}",w,16,True,n=500)
    assert (r["workload_sha256"],r["result_sha256"])==expected, "MCP parity mismatch"
   except Exception as exc:
    (o/"results.json").write_text(json.dumps(dict(status="failed",runs=rows,error=dict(pair=i,workers=w,capacity=n,reason=type(exc).__name__)),indent=1)+"\n")
    raise
   b=counters()
   r["cgroup_delta"]={k:b[k]-a[k] for k in b}
   r["after_first_12_ms"]=r.pop("later_84_ms")
   rows.append(dict(pair=i,capacity=n,**r))
   (o/"results.json").write_text(json.dumps(dict(status="running" if len(rows)<60 else "passed",runs=rows),indent=1)+"\n")
   print(f"measured block={i+1} workers={w} capacity={n}",flush=True)
print("AEV_MCP_2_4_BENCH_PASSED",len(rows),len(rows)*500,flush=True)
