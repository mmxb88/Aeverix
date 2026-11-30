#!/usr/bin/env python3
"""Offline release-candidate audit; never publishes or reads credentials."""
import argparse, hashlib, json, re, struct, tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {'linux-amd64/aevrix-mcp': 'elf', 'windows-amd64/aevrix-mcp.exe': 'pe', 'darwin-arm64/aevrix-mcp': 'mach'}
EXPECTED = {'package/'+p for p in ['package.json', 'README.md', 'launcher.cjs', 'manifest.json', 'GO-NOTICES.txt', *('bin/'+x for x in TARGETS)]}
MAX_TOTAL = 48 << 20

def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key')
        result[key] = value
    return result

def load(data):
    return json.loads(data, object_pairs_hook=no_duplicates)

def binary_ok(data, target):
    if target == 'elf':
        return len(data) >= 64 and data[:6] == b'\x7fELF\x02\x01' and struct.unpack_from('<H',data,18)[0] == 62
    if target == 'pe':
        if len(data) < 64 or data[:2] != b'MZ': return False
        offset = struct.unpack_from('<I',data,60)[0]
        return offset+6 <= len(data) and data[offset:offset+6] == b'PE\0\0\x64\x86'
    return len(data) >= 32 and data[:8] == b'\xcf\xfa\xed\xfe\x0c\x00\x00\x01'

def audit(archive, root=ROOT):
    checks = []
    def check(ok, label):
        if not ok: raise ValueError(label)
        checks.append(label)
    files = {}
    total = 0
    with tarfile.open(archive, 'r:gz') as tar:
        for member in tar:
            check(member.isfile() and member.name in EXPECTED and member.name not in files, 'allowed regular unique entry: '+member.name)
            total += member.size
            if total > MAX_TOTAL: raise ValueError('archive exceeds uncompressed limit')
            files[member.name] = tar.extractfile(member).read()
    check(set(files) == EXPECTED, 'exact package allowlist')
    def get(name): return files['package/'+name]
    pkg, server, manifest = load(get('package.json')), load((root/'server.json').read_bytes()), load(get('manifest.json'))
    check(pkg == load((root/'npm/package.json').read_bytes()), 'source/package metadata identical')
    check(get('launcher.cjs') == (root/'npm/launcher.cjs').read_bytes(), 'launcher identical')
    check(get('README.md') == (root/'npm/README.md').read_bytes(), 'README identical')
    check(pkg['name'] == 'aeverix-mcp' and pkg['mcpName'] == server['name'] == 'io.github.mmxb88/aeverix', 'package and namespace identity')
    check(re.fullmatch(r'\d+\.\d+\.\d+',pkg['version']) is not None and pkg['version']==server['version'], 'version identity')
    check(pkg.get('private') is True and pkg.get('license') == 'UNLICENSED', 'private publication guard')
    check(not any(k in pkg for k in ('scripts','dependencies','devDependencies','optionalDependencies','peerDependencies','bundledDependencies','bundleDependencies')), 'no scripts or npm dependencies')
    check(pkg.get('bin') == {'aeverix-mcp':'launcher.cjs'}, 'launcher entrypoint')
    check(server.get('$schema')=='https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json', 'pinned schema identity (not full validation)')
    check(0<len(server['description'])<=100, 'description length')
    check(server['packages']==[{'registryType':'npm','registryBaseUrl':'https://registry.npmjs.org','identifier':pkg['name'],'version':pkg['version'],'transport':{'type':'stdio'}}], 'registry package identity and stdio transport')
    check(set(manifest)==set(TARGETS), 'exact binary manifest')
    for name,target in TARGETS.items():
        data=get('bin/'+name)
        check(hashlib.sha256(data).hexdigest()==manifest[name], 'binary digest: '+name)
        check(binary_ok(data,target), 'binary format and architecture: '+name)
    notices=get('GO-NOTICES.txt')
    check(b'The Go Authors' in notices and b'Redistribution and use' in notices and b'PATENTS' in notices, 'Go notices present (not legal certification)')
    return {'status':'candidate_pass','checks':checks,'count':len(checks),'sha256':hashlib.sha256(Path(archive).read_bytes()).hexdigest(),'public_ready':False,'pending':['license approval and notices review','npm ownership/version and authentication','official schema and MCP SDK validation','authenticated publication and registry verification']}

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('archive',type=Path);args=parser.parse_args()
    try: print(json.dumps(audit(args.archive),indent=2))
    except (ValueError,KeyError,TypeError,OSError,tarfile.TarError) as e: parser.exit(1,'preflight failed: '+str(e)+'\n')
