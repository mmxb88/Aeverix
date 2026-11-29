#!/usr/bin/env python3
"""Build an offline npm package with bundled native MCP servers."""
import argparse, hashlib, json, os, shutil, subprocess, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TARGETS=('linux-amd64','windows-amd64','darwin-arm64')
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory() as d:
    package=Path(d)/'package';shutil.copytree(ROOT/'npm',package)
    goroot=Path(subprocess.check_output(['go','env','GOROOT'],text=True).strip())
    notices=b"Go toolchain notices\n\nLICENSE\n"+(goroot/'LICENSE').read_bytes()+b"\nPATENTS\n"+(goroot/'PATENTS').read_bytes()
    (package/'GO-NOTICES.txt').write_bytes(notices)
    manifest={}
    for target in TARGETS:
        osname,arch=target.split('-');rel=target+'/aevrix-mcp'+('.exe' if osname=='windows' else '')
        dest=package/'bin'/rel;dest.parent.mkdir(parents=True)
        env=dict(os.environ,GOOS=osname,GOARCH=arch,CGO_ENABLED='0',GOPROXY='off',GOSUMDB='off',GOTOOLCHAIN='local')
        subprocess.run(['go','build','-trimpath','-buildvcs=false','-o',str(dest),'./cmd/aevrix-mcp'],cwd=ROOT,env=env,check=True)
        dest.chmod(0o755);manifest[rel]=hashlib.sha256(dest.read_bytes()).hexdigest()
    (package/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    subprocess.run(['npm','pack','--offline','--ignore-scripts','--pack-destination',str(out)],cwd=package,check=True)
