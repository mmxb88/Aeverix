import importlib.util,json,sys
from pathlib import Path
import types
m=types.ModuleType("matrix")
f=Path("/var/lib/aevrix-pc-d95a176ebcac/matrix.py")
raw=f.read_text()
assert raw.count('"/usr/bin/time"')==1
exec(compile(raw.replace('"/usr/bin/time"','"/var/lib/aevrix-pc-ca7ba3fd3fa0/mcp-time.py"'),str(f),"exec"),m.__dict__)
o=Path(sys.argv[1]); rows=[]; expected=None
for i in range(15):
 for n in ((8,16) if i%2==0 else (16,8)):
  r=m.run(o/f"mcp-{n}",o,f"p{i:02d}-c{n}",1,16,True,n=500)
  r["after_first_12_ms"]=r.pop("later_84_ms")
  digest=(r["workload_sha256"],r["result_sha256"])
  if expected and digest!=expected: raise ValueError("parity mismatch")
  expected=digest;rows.append(dict(pair=i,capacity=n,**r))
  (o/"results.json").write_text(json.dumps(dict(runs=rows),indent=1)+"\n")
  print(f"measured pair={i+1} capacity={n}",flush=True)
print("AEV_MCP_BENCH_PASSED",len(rows),len(rows)*500,flush=True)
