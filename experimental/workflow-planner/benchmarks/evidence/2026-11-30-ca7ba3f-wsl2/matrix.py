import hashlib
import json
import math
import os
from pathlib import Path
import re
import select
import signal
import statistics
import subprocess
import sys
import time

ROOT = Path("/var/lib/aevrix-pc-d95a176ebcac")
SHAS = {"A":"047ce775e515738b15510166d69fc52420f6bb42","B":"7cdae59dc8c160820de676ceeffbb5daf01eabd6","C":"d95a176ebcac48b93fe50670ab1bff8290a5fe00"}
def percent(v,p): return sorted(v)[max(0,math.ceil(len(v)*p)-1)]
def stat(v): return {"mean":statistics.fmean(v),"median":statistics.median(v),"p95":percent(v,.95),"p99":percent(v,.99)}
def blob(z):return hashlib.sha256(z).hexdigest()
def request(x): return (json.dumps(x, separators=(",",":"))+"\n").encode()
def envcg():
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        if line.startswith("0::"):return Path("/sys/fs/cgroup")/line[3:].lstrip("/")
def read_count(p):
    try:return int(p.read_text().strip())
    except (ValueError,OSError):return None
def calls(width,n):
    prefix="".join(f"let v{j} = {j};\n" for j in range(120))
    for i in range(n):
        a={"id":"source","code":prefix+f"emit {i%12+6};","fuel":2000,"depends_on":[]}
        b={"id":"sink","code":"emit input_x * 7;","fuel":100,"depends_on":["source"]}
        extra=[{"id":f"independent{j}","code":f"emit {j+1};","fuel":25,"depends_on":[]} for j in range(width-2)]
        record=i%2
        if record:
            for t in [a,b,*extra]:t.update(fields=[{"name":"value","type":"int"}],bindings=[])
            b["bindings"]=[{"name":"input_x","from":"source","field":"value"}]
        else:
            for t in [a,b,*extra]:t.update(output_type="int",bindings=[])
            b["bindings"]=[{"name":"input_x","from":"source"}]
        args={"tasks":[a,b,*extra]}
        exp={"source":i%12+6,"sink":(i%12+6)*7,**{f"independent{j}":j+1 for j in range(width-2)}}
        yield request({"jsonrpc":"2.0","id":i+2,"method":"tools/call","params":{"name":"aevrix_recordflow" if record else "aevrix_typedflow","arguments":args}}),exp,record
def run(binary,out,key,workers,width,cache,n=96):
    cg=envcg()
    commands=["/usr/bin/time","-f","%M %U %S","-o",str(out/(key+".time")),str(binary),f"--workers={workers}","--fuel=8192","--output-bytes=1000","--allow-emit",f"--bound-cache={str(cache).lower()}"]
    times=[]; cgroups=[]; returned=[]; load=hashlib.sha256()
    beg=time.monotonic_ns()
    with (out/(key+".stderr")).open("xb") as err:
        p=subprocess.Popen(commands,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,env={**os.environ,"GOMAXPROCS":"2","GOGC":"100","GOMEMLIMIT":"off","GODEBUG":"gctrace=1","LC_ALL":"C"},start_new_session=True)
        def recv():
            if not select.select([p.stdout],[],[],8)[0]:raise TimeoutError("MCP response")
            return json.loads(p.stdout.readline(2**20))
        try:
            p.stdin.write(request({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25"}}));p.stdin.flush()
            if recv()["result"]["protocolVersion"]!="2025-11-25":raise ValueError("MCP handshake")
            p.stdin.write(request({"jsonrpc":"2.0","method":"notifications/initialized"}));p.stdin.flush()
            for i,(line,exp,record) in enumerate(calls(width,n)):
                load.update(line)
                t=time.monotonic_ns();p.stdin.write(line);p.stdin.flush();row=recv();times.append((time.monotonic_ns()-t)/1e6)
                if row["id"]!=i+2 or row["result"]["isError"]: raise ValueError("MCP call failed")
                d=row["result"]["structuredContent"]
                got={name:d["records"][name]["value"] if record else d["values"][name] for name in exp}
                if got!={k:{"type":"int","int":str(v)} for k,v in exp.items()}:raise ValueError("result parity")
                returned.append(got)
                if cg is not None:
                    sample=read_count(cg/"memory.current")
                    if sample is not None:cgroups.append(sample)
            p.stdin.close()
            if p.wait(timeout=8)!=0: raise RuntimeError("engine unsuccessful")
        finally:
            if p.poll() is None:
                os.killpg(p.pid,signal.SIGTERM)
                try:p.wait(timeout=2)
                except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
    sec=(time.monotonic_ns()-beg)/1e9
    rss,u,s=(out/(key+".time")).read_text().split()
    gc=sum(1 for l in (out/(key+".stderr")).open() if re.match(r"^gc [0-9]+ @",l))
    return {"workflow_tasks":width,"workers":workers,"cache":cache,"per_request_ms":times,"cold_first_12_ms":stat(times[:12]),"later_84_ms":stat(times[12:]),"wall_s":sec,"rss_peak_kib":int(rss),"cpu_user_s":float(u),"cpu_system_s":float(s),"requests_per_s":n/sec,"gc_events":gc,"cgroup_memory_current_peak_sampled_bytes":max(cgroups,default=None),"workload_sha256":load.hexdigest(),"result_sha256":blob(request(returned))}
def main():
    o,b=map(Path,sys.argv[1:])
    o.mkdir(mode=0o700)
    bins={n:b/f"mcp-{n}" for n in SHAS}
    report={"status":"started","commits":SHAS,"scope":"WSL2 stdio; instrumented synthetic workflow; cgroup sampled includes harness and page cache; no cloud","binary_sha256":{n:blob(p.read_bytes()) for n,p in bins.items()},"runs":[],"errors":[]}
    seq=[list("ABC"),list("BCA"),list("CAB")]
    fp=o/"matrix.json"
    try:
        for w in (1,2,4):
            for size in (2,8,16):
                for cache in (False,True):
                    expected=None
                    for rnd,order in enumerate(seq):
                        for n in order:
                            k=f"{n}-w{w}-n{size}-c{int(cache)}-r{rnd}"
                            try:
                                row=run(bins[n],o,k,w,size,cache)
                                digest=(row["workload_sha256"],row["result_sha256"])
                                if expected and digest!=expected: raise ValueError("cross-version parity")
                                expected=digest
                                report["runs"].append({"version":n,"round":rnd,**row})
                            except (OSError,ValueError,KeyError,RuntimeError,subprocess.SubprocessError) as e:
                                report["errors"].append({"key":k,"error_type":type(e).__name__,"reason":str(e)[:120]})
                                break
                        if report["errors"] and report["errors"][-1]["key"].endswith(f"w{w}-n{size}-c{int(cache)}-r{rnd}"):break
                    fp.write_text(json.dumps(report,indent=1)+"\n")
                    print(f"workers={w} tasks={size} cache={cache} runs={len(report['runs'])} failures={len(report['errors'])}",flush=True)
        report["status"]="passed" if not report["errors"] else "partial"
    finally:
        fp.write_text(json.dumps(report,indent=1)+"\n")
    return 0 if report["status"]=="passed" else 1
if __name__=="__main__":sys.exit(main())

