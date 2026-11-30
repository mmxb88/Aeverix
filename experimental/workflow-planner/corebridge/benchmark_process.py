#!/usr/bin/env python3
"""Paired Linux MCP process benchmark; no network or hosted runner."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import tempfile
import time


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def workload(count):
    rows = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"}]
    prefix = "".join(f"let v{j} = {j};\n" for j in range(120))
    for i in range(count):
        a = {"id": "source", "code": prefix + f"emit {i % 12 + 6};", "fuel": 2000, "depends_on": []}
        b = {"id": "sink", "code": "emit input_x * 7;", "fuel": 100, "depends_on": ["source"]}
        if i % 2:
            a.update(fields=[{"name": "value", "type": "int"}], bindings=[])
            b.update(fields=[{"name": "value", "type": "int"}], bindings=[{"name": "input_x", "from": "source", "field": "value"}])
        else:
            a.update(output_type="int", bindings=[])
            b.update(output_type="int", bindings=[{"name": "input_x", "from": "source"}])
        rows.append({"jsonrpc": "2.0", "id": i + 2, "method": "tools/call", "params": {"name": "aevrix_recordflow" if i % 2 else "aevrix_typedflow", "arguments": {"tasks": [a, b]}}})
    return ("\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "\n").encode()


def validate(output, count):
    rows = [json.loads(line) for line in output.splitlines()]
    require(len(rows) == count + 1, "incorrect response count")
    require(rows[0]["id"] == 1 and rows[0]["result"]["protocolVersion"] == "2025-11-25", "handshake mismatch")
    for i, row in enumerate(rows[1:]):
        require(row["id"] == i + 2 and row["result"]["isError"] is False, "failed or unordered call")
        d = row["result"]["structuredContent"]
        for name, expected in (("source", i % 12 + 6), ("sink", (i % 12 + 6) * 7)):
            v = d["records"][name]["value"] if i % 2 else d["values"][name]
            require(v == {"type": "int", "int": str(expected)}, "incorrect task result")


def measure(binary, payload, count, env):
    with tempfile.TemporaryDirectory() as tmp:
        timing = Path(tmp) / "time"
        start = time.monotonic_ns()
        proc = subprocess.run(["/usr/bin/time", "-f", "%M %U %S", "-o", str(timing), str(binary),
                               "--workers=1", "--fuel=2100", "--output-bytes=100", "--allow-emit", "--bound-cache"],
                              input=payload, capture_output=True, timeout=120, env=env, check=True)
        elapsed = (time.monotonic_ns() - start) / 1e6
        require(not proc.stderr, "unexpected stderr")
        validate(proc.stdout, count)
        rss, user, system = timing.read_text().split()
        return {"rss_kib": int(rss), "user_s": float(user), "system_s": float(system),
                "elapsed_ms": elapsed, "response_sha256": digest(proc.stdout)}


def compare(before, after, count, rounds):
    require(12 <= count <= 5000 and 3 <= rounds <= 20, "count 12..5000, rounds 3..20")
    paths = {"before": Path(before).resolve(), "after": Path(after).resolve()}
    env = dict(os.environ, GOMAXPROCS="2", GOGC="100", GOMEMLIMIT="off", LC_ALL="C")
    for key in ("GODEBUG", "GOTRACEBACK"):
        env.pop(key, None)
    payload = workload(count)
    hashes = {key: digest(p.read_bytes()) for key, p in paths.items()}
    samples = {key: [] for key in paths}
    reference = None
    for i in range(rounds):
        for key in (("before", "after") if i % 2 == 0 else ("after", "before")):
            row = measure(paths[key], payload, count, env)
            if reference is None:
                reference = row["response_sha256"]
            require(row["response_sha256"] == reference, "response parity failed")
            samples[key].append(row)
    require(all(digest(p.read_bytes()) == hashes[k] for k, p in paths.items()), "binary changed during benchmark")
    metrics = ("rss_kib", "user_s", "system_s", "elapsed_ms")
    summary = {k: {m: {"median": statistics.median(r[m] for r in v), "min": min(r[m] for r in v), "max": max(r[m] for r in v)} for m in metrics} for k, v in samples.items()}
    return {"status": "ok", "scope": "local process RSS and CPU, not cgroup aggregate or cloud cost",
            "host": platform.platform(), "count_per_run": count, "rounds": rounds, "binary_sha256": hashes,
            "workload_sha256": digest(payload), "go_env": {k: env[k] for k in ("GOMAXPROCS", "GOGC", "GOMEMLIMIT")},
            "samples": samples, "summary": summary}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before")
    p.add_argument("after")
    p.add_argument("--count", type=int, default=500)
    p.add_argument("--rounds", type=int, default=5)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    with a.output.open("x") as f:
        try:
            result = compare(a.before, a.after, a.count, a.rounds)
        except Exception as e:
            json.dump({"status": "failed", "error": str(e)}, f, indent=2)
            raise
        json.dump(result, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
