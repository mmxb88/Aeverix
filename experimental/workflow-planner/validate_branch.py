#!/usr/bin/env python3
"""Offline validation of the committed experimental planner tree (Linux)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

PREFIX = 'experimental/workflow-planner'


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], text=True, env={**os.environ, 'GIT_NO_LAZY_FETCH': '1'}).strip()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path, default=Path.cwd())
    p.add_argument('--commit', required=True, help='Exact 40-character Git commit SHA')
    p.add_argument('--output', required=True, type=Path, help='New evidence directory')
    a = p.parse_args()
    if not re.fullmatch('[0-9a-f]{40}', a.commit):
        p.error('--commit must be a full lowercase SHA-1')
    if not sys.platform.startswith('linux'):
        p.error('Linux required for race and GNU time validation')
    repo = a.repo.resolve()
    if git(repo, 'rev-parse', '--verify', a.commit + '^{commit}') != a.commit:
        p.error('commit does not resolve exactly')
    out = a.output.resolve()
    if out == repo or repo in out.parents:
        p.error('evidence directory must be outside the repository')
    out.mkdir(parents=True, exist_ok=False)
    report = {'status': 'failed', 'commit': a.commit, 'scope': 'three Go modules, experimental C99 and workflow MCP regression; local Linux only', 'steps': []}
    env = {**os.environ, 'GOTOOLCHAIN': 'local', 'GOPROXY': 'off', 'GOSUMDB': 'off', 'GOWORK': 'off', 'GOENV': 'off', 'GOFLAGS': '', 'CGO_ENABLED': '1', 'PYTHONOPTIMIZE': '', 'PYTHONDONTWRITEBYTECODE': '1', 'GIT_NO_LAZY_FETCH': '1'}
    def run(name, cwd, args, timeout=300, test_json=False):
        log = out / (name + '.log')
        start = time.monotonic()
        with log.open('wb') as f:
            try:
                code = subprocess.run(args, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT, timeout=timeout).returncode
            except subprocess.TimeoutExpired:
                code = 124
            except OSError as e:
                f.write(str(e).encode())
                code = 127
        row = {'name': name, 'command': args, 'returncode': code, 'seconds': round(time.monotonic()-start, 3), 'log': log.name, 'sha256': sha256(log)}
        if test_json:
            events = []
            for line in log.read_text(errors='replace').splitlines():
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
            row['test_pass_events'] = sum(e.get('Action') == 'pass' and 'Test' in e for e in events)
            row['package_pass_events'] = sum(e.get('Action') == 'pass' and 'Test' not in e for e in events)
            if not row['test_pass_events'] or not row['package_pass_events'] or any(e.get('Action') == 'fail' for e in events):
                row['invalid_test_evidence'] = True
        report['steps'].append(row)
        print(name, code, flush=True)
        if code or row.get('invalid_test_evidence'):
            raise RuntimeError('validation failed: ' + name)
    try:
        # A Git archive avoids local edits and untracked files. The hash manifest
        # makes the source identity and every retained log independently auditable.
        report['tree'] = git(repo, 'rev-parse', a.commit + ':' + PREFIX)
        entries = git(repo, 'ls-tree', '-r', '-z', a.commit, '--', PREFIX).split('\0')
        expected = {}
        for entry in filter(None, entries):
            meta, path = entry.split('\t', 1)
            mode, kind, oid = meta.split()
            if kind != 'blob' or mode not in ('100644', '100755') or not path.startswith(PREFIX + '/'):
                raise RuntimeError('unsupported tree entry: ' + path)
            expected[path[len(PREFIX)+1:]] = oid
        if not expected:
            raise RuntimeError('empty experimental tree')
        with tempfile.TemporaryDirectory(prefix='aevrix-validation-') as tmp:
            tmp = Path(tmp)
            archive = tmp / 'source.tar'
            run('archive', repo, ['git', 'archive', '--format=tar', '--output=' + str(archive), a.commit, PREFIX])
            report['archive_sha256'] = sha256(archive)
            root = tmp / 'source'
            root.mkdir()
            run('extract', root, ['tar', '-xf', str(archive)])
            base = root / PREFIX
            files = sorted(x for x in base.rglob('*') if x.is_file())
            actual = {}
            for x in files:
                data = x.read_bytes()
                actual[str(x.relative_to(base))] = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
            if actual != expected:
                raise RuntimeError('archive differs from committed Git blobs')
            manifest = out / 'source-sha256.json'
            manifest.write_text(json.dumps({str(x.relative_to(base)): sha256(x) for x in files}, indent=2) + '\n')
            report['source_files'] = len(files)
            report['source_manifest_sha256'] = sha256(manifest)
            for tool, args in [('go', ['version']), ('gcc', ['--version']), ('clang', ['--version']), ('time', ['--version'])]:
                executable = '/usr/bin/time' if tool == 'time' else shutil.which(tool)
                if not executable:
                    raise RuntimeError('missing tool: ' + tool)
                run('version-' + tool, base, [executable, *args])
            for name, module in [('planner', base), ('nativecore', base / 'nativecore'), ('corebridge', base / 'corebridge')]:
                run(name + '-race', module, ['go', 'test', '-race', '-count=1', '-json', './...'], test_json=True)
                run(name + '-vet', module, ['go', 'vet', './...'])
            binaries = tmp / 'bin'
            binaries.mkdir()
            native = str(binaries / 'aevrix')
            c99 = str(binaries / 'aevrix-c99')
            workflow = str(binaries / 'aevrix-workflow-mcp')
            for name, module, path, pkg in [('native', base/'nativecore', native, './cmd/aevrix'), ('c99', base/'nativecore', c99, './cmd/aevrix-c99'), ('workflow', base/'corebridge', workflow, './cmd/aevrix-workflow-mcp')]:
                run('build-' + name, module, ['go', 'build', '-trimpath', '-o', path, pkg])
            for name in ('reductions', 'search', 'text'):
                run('c99-' + name, base/'nativecore', [sys.executable, 'tests/' + name + '_smoke.py', native, c99])
            for name in ('bound_cache', 'cache_capacity', 'resource_window'):
                run('mcp-' + name, base/'corebridge', [sys.executable, 'mcp_' + name + '_smoke.py', workflow])
            report['status'] = 'passed'
    except (RuntimeError, OSError, subprocess.CalledProcessError) as e:
        report['error'] = str(e)
        print(str(e), file=sys.stderr)
    finally:
        (out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    sys.exit(main())
