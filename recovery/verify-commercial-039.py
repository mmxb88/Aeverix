#!/usr/bin/env python3
"""Verify one fixed Sandbox release candidate and run its full offline suite."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import sqlite3
import shutil
import stat
import subprocess
import sys
import tempfile

SOURCE = '065d9058fb9ac4e1f44b23828b20a2b23143d7d1'
EXPECTED_TESTS = 252
EXPECTED_FILES = 66
ARCHIVE_PIN = '2c05a7bdd3a4a7e1605688a086105a2ade394c0cd22064033027611592ae8195'
DEPENDENCY = '46.0.4'
MANIFEST = Path(__file__).with_name('commercial-039-release-manifest.txt')


def blob(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode('ascii')+b'\0'+raw).hexdigest()


def load_manifest(path=MANIFEST):
    entries = {}
    for line in path.read_text(encoding='ascii').splitlines():
        match = re.fullmatch(r'([0-9a-f]{40}) ([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*)', line)
        if not match:
            raise ValueError('invalid release manifest')
        sha, name = match.groups()
        if name in entries or any(p in ('.', '..') for p in name.split('/')):
            raise ValueError('invalid manifest path')
        entries[name] = sha
    if len(entries) != EXPECTED_FILES or 'professional-original.zip' not in entries:
        raise ValueError('incomplete release manifest')
    return entries


def inspect(root, entries):
    missing, changed, unexpected = [], [], []
    for name, expected in entries.items():
        p = root / name
        if not p.exists():
            missing.append(name)
        elif p.is_symlink() or p.resolve() != p or not p.is_file():
            changed.append(name)
        else:
            raw = p.read_bytes()
            if blob(raw) != expected or (name == 'professional-original.zip' and hashlib.sha256(raw).hexdigest() != ARCHIVE_PIN):
                changed.append(name)
    for p in root.rglob('*'):
        if p.is_symlink() or (p.is_file() and (p.suffix in ('.py', '.json', '.zip', '.pth', '.so', '.pyd') or p.name == 'requirements.txt')):
            name = p.relative_to(root).as_posix()
            if name not in entries:
                unexpected.append(name)
    return dict(expected=len(entries), matched=len(entries)-len(missing)-len(changed),
                missing=sorted(missing), changed=sorted(changed), unexpected=sorted(unexpected))


def private_log(path):
    path = path.absolute()
    st = path.parent.stat()
    if not stat.S_ISDIR(st.st_mode) or (os.name == 'posix' and (st.st_uid != os.getuid() or st.st_mode & 0o077)):
        raise ValueError('private log directory required')
    return os.fdopen(os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os, 'O_BINARY', 0), 0o600), 'wb')


def run_suite(root, entries, log):
    # Isolate secrets and user Python config. The runner is NOT a network sandbox;
    # use a disposable offline host allowing loopback only for actual acceptance.
    env = {k: os.environ[k] for k in ('PATH','SystemRoot','WINDIR','COMSPEC') if k in os.environ}
    with tempfile.TemporaryDirectory(prefix='aevrix-verify-') as tmp:
        stage = Path(tmp)/'source'
        stage.mkdir()
        for name in entries:
            target = stage/name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root/name, target)
        verified = inspect(stage, entries)
        if verified['matched'] != len(entries) or verified['unexpected']:
            raise ValueError('staged source mismatch')
        env.update(HOME=tmp, USERPROFILE=tmp, TEMP=tmp, TMP=tmp, TMPDIR=tmp,
                   PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1')
        proc = subprocess.run([sys.executable, '-B', '-m', 'unittest', 'discover', '-v'],
                              cwd=stage, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=180, check=False)
    raw = proc.stdout
    log.write(raw); log.flush(); os.fsync(log.fileno())
    summary = re.findall(rb'^Ran (\d+) tests? in ([0-9.]+)s\r?$', raw, re.M)
    clean = (proc.returncode == 0 and len(summary) == 1 and int(summary[0][0]) == EXPECTED_TESTS
             and re.search(rb'^OK\r?$', raw, re.M) is not None
             and re.search(rb'(?m)^FAILED|ResourceWarning|\bskipped=', raw) is None)
    return dict(status='passed' if clean else 'failed', exit_code=proc.returncode,
                tests=int(summary[0][0]) if len(summary)==1 else None,
                seconds=float(summary[0][1]) if len(summary)==1 else None,
                log_sha256=hashlib.sha256(raw).hexdigest())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--check-only', action='store_true')
    parser.add_argument('--log', type=Path)
    args = parser.parse_args(argv)
    report = dict(source_commit=SOURCE, expected_tests=EXPECTED_TESTS,
                  python=sys.version.split()[0], sqlite=sqlite3.sqlite_version)
    try:
        root = args.source.resolve(strict=True)
        if not root.is_dir(): raise ValueError('source directory required')
        entries = load_manifest()
        report['files'] = inspect(root, entries)
        report['cryptography'] = importlib.metadata.version('cryptography')
        valid = (report['files']['matched'] == EXPECTED_FILES and not report['files']['unexpected']
                 and report['cryptography'] == DEPENDENCY)
        if not valid:
            report['status'] = 'preflight_refused'
        elif args.check_only:
            report['status'] = 'files_verified_only'
        elif args.log is None or args.log.resolve().is_relative_to(root):
            report['status'] = 'private_external_log_required'
        else:
            with private_log(args.log) as log:
                report.update(run_suite(root, entries, log))
    except Exception as exc:
        report.update(status='unavailable', error_type=type(exc).__name__)
    print(json.dumps(report, sort_keys=True))
    return 0 if report['status'] in ('passed', 'files_verified_only') else 3


if __name__ == '__main__':
    sys.exit(main())
