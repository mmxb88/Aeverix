#!/usr/bin/env python3
"""Build portable ZIPs from local sources, without network dependencies."""
import argparse, hashlib, json, os, subprocess, tempfile, zipfile
from pathlib import Path
VERSION='0.0.29'
ROOT=Path(__file__).resolve().parents[1]
TARGETS=('linux-amd64','windows-amd64','darwin-arm64')
COMMANDS=('aevrix','aevrix-mcp','aevrix-c99','aevrix-wasm')
GUIDE='''AEVRIX reconstruction 0.0.29 (not the original release).
Extract the entire ZIP to a directory you control. Verify SHA256SUMS.txt.
Linux/macOS: chmod +x bin/aevrix bin/aevrix-mcp bin/aevrix-c99 bin/aevrix-wasm if needed.
Run bin/aevrix -allow-emit examples/functions.aev (Windows: bin\\aevrix.exe -allow-emit examples\\functions.aev).
Expected output: 720. For the VM, use -engine bytecode; for automatic selection use -engine auto. Inspect the plan with -engine auto -plan.
For MCP stdio, replace the command placeholder in mcp-config.example.json with
an absolute executable path. Add "--allow-emit" to args only if authorized. Client interoperability has not been certified.
Linux isolated modes need Linux amd64 and trusted /usr/bin/prlimit. No complete
security sandbox. C99 generation requires a separate compiler to build output.
Direct C99 compiler: bin/aevrix-c99 -direct -allow-emit examples/direct-wasm.aev > program.c.
Compile program.c separately with a C99 compiler.
Direct WASM compiler: bin/aevrix-wasm -allow-emit examples/direct-wasm.aev > program.wasm.
Linux runtime tested; Windows/macOS are unsigned cross-builds, not runtime-tested.
No GPU backend, no live Stripe service. No administrator privileges required.
'''
def sha(data): return hashlib.sha256(data).hexdigest()
def build(target,out):
    osname,arch=target.split('-')
    env=dict(os.environ,GOOS=osname,GOARCH=arch,CGO_ENABLED='0',GOPROXY='off',GOSUMDB='off',GOTOOLCHAIN='local')
    suffix='.exe' if osname=='windows' else ''
    items={}
    with tempfile.TemporaryDirectory() as d:
        for cmd in COMMANDS:
            path=Path(d)/(cmd+suffix)
            subprocess.run(['go','build','-trimpath','-buildvcs=false','-o',str(path),'./cmd/'+cmd],cwd=ROOT,env=env,check=True)
            items['bin/'+path.name]=path.read_bytes()
    for path in sorted((ROOT/'examples').glob('*.aev')): items['examples/'+path.name]=path.read_bytes()
    items['README.txt']=GUIDE.encode()
    items['mcp-config.example.json']=(json.dumps({'mcpServers':{'aevrix':{'command':'REPLACE_WITH_ABSOLUTE_PATH_TO_aevrix-mcp'+suffix,'args':[]}}},indent=2)+'\n').encode()
    items['SHA256SUMS.txt']=''.join(f'{sha(data)}  {name}\n' for name,data in sorted(items.items())).encode()
    path=out/f'AEVRIX-{VERSION}-{target}.zip'
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,data in sorted(items.items()):
            info=zipfile.ZipInfo(name,(2026,1,1,0,0,0)); info.create_system=3
            info.external_attr=(0o100000|(0o755 if name.startswith('bin/') else 0o644))<<16
            z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    print(f'{sha(path.read_bytes())}  {path.name}',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--out',type=Path,required=True); p.add_argument('--target',choices=TARGETS,action='append'); a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    for target in a.target or TARGETS: build(target,a.out.resolve())
