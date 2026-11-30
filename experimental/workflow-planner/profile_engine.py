#!/usr/bin/env python3
"""Offline CPU/heap attribution for the cached native workflow benchmarks."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

BENCH = {"typed": "^BenchmarkWorkflowBoundCache/typed_cached$", "record": "^BenchmarkWorkflowBoundCache/record_cached$"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(args, cwd, env, log):
    with log.open("xb") as out:
        subprocess.run(args, cwd=cwd, env=env, stdout=out, stderr=subprocess.STDOUT, check=True, timeout=180)
    return log.read_text(errors="replace")


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True, timeout=30).strip()


def profile(repo, commit, output):
    repo, output = repo.resolve(), output.resolve()
    if not re.fullmatch(r"[0-9a-f]{40}", commit) or git(repo, "rev-parse", "HEAD") != commit:
        raise ValueError("checkout must match exact requested commit")
    if git(repo, "status", "--porcelain", "--untracked-files=all"):
        raise ValueError("checkout must be clean")
    if output == repo or repo in output.parents:
        raise ValueError("output must be outside checkout")
    module = repo / "experimental/workflow-planner/corebridge"
    env = dict(os.environ, GOTOOLCHAIN="local", GOPROXY="off", GOSUMDB="off", GOENV="off", GOWORK="off", GOFLAGS="", CGO_ENABLED="0", GOMAXPROCS="2", GOGC="100", GOMEMLIMIT="off", LC_ALL="C")
    for key in ("GODEBUG", "GOTRACEBACK"):
        env.pop(key, None)
    output.mkdir(parents=True, exist_ok=False)
    manifest = {"status": "failed", "commit": commit, "scope": "Go CPU samples and heap allocation attribution, not peak RSS or timing comparison", "runs": {}}
    try:
        manifest["go"] = run(["go", "version"], module, env, output / "go-version.txt").strip()
        binary = output / "bridge.test"
        run(["go", "test", "-buildvcs=false", "-trimpath", "-c", "-o", str(binary), "."], module, env, output / "build.txt")
        manifest["binary_sha256"] = digest(binary)
        for name, pattern in BENCH.items():
            for kind in ("cpu", "mem"):
                raw = output / (name + "-" + kind + ".pprof")
                flags = ["-test.cpuprofile=" + str(raw)] if kind == "cpu" else ["-test.memprofile=" + str(raw), "-test.memprofilerate=1"]
                log = output / (name + "-" + kind + ".txt")
                text = run([str(binary), "-test.run=^$", "-test.bench=" + pattern, "-test.benchtime=2s", "-test.benchmem", *flags], output, env, log)
                if not raw.is_file() or raw.stat().st_size == 0 or not re.search(r"(?m)^BenchmarkWorkflowBoundCache/" + name + r"_cached(?:-\d+)?\s+\d+\s+", text):
                    raise ValueError("missing benchmark result or profile")
                for index in (["cpu"] if kind == "cpu" else ["alloc_space", "alloc_objects", "inuse_space", "inuse_objects"]):
                    run(["go", "tool", "pprof", "-top", "-nodecount=30", "-sample_index=" + index, str(binary), str(raw)], output, env, output / (name + "-" + index + "-top.txt"))
                manifest["runs"][name + "-" + kind] = digest(raw)
        if git(repo, "rev-parse", "HEAD") != commit or git(repo, "status", "--porcelain", "--untracked-files=all") or digest(binary) != manifest["binary_sha256"]:
            raise ValueError("source or binary changed")
        manifest["status"] = "ok"
    finally:
        manifest["files"] = {p.name: digest(p) for p in sorted(output.iterdir()) if p.is_file()}
        (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    profile(a.repo, a.commit, a.output)


if __name__ == "__main__":
    main()
