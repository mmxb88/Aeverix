#!/usr/bin/env python3
"""Compare real MCP subprocess peak RSS; Linux GNU time, no LLM or network."""
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import tempfile


def workload():
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "benchmark", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
    ]
    tasks = [{"id": f"t{i:02}", "code": "emit list_sum(ints(6,7,29));", "fuel": 100, "depends_on": [], "fields": [{"name": "amount", "type": "int"}], "bindings": []} for i in range(8)]
    for i in range(500):
        requests.append({"jsonrpc": "2.0", "id": i + 2, "method": "tools/call", "params": {"name": "aevrix_recordflow", "arguments": {"tasks": tasks}}})
    return b"".join(json.dumps(r).encode() + b"\n" for r in requests)


def measure(binary, adaptive, path):
    args = ["/usr/bin/time", "-f", "%M", "-o", str(path), str(pathlib.Path(binary).resolve()), "--allow-emit", "--workers", "4", "--fuel", "1000"]
    if adaptive:
        args.append("--adaptive-workers")
    proc = subprocess.run(args, input=workload(), capture_output=True, env={**os.environ, "GOMAXPROCS": "2"}, timeout=60, check=True)
    assert not proc.stderr, proc.stderr
    rows = [json.loads(line) for line in proc.stdout.splitlines()]
    assert len(rows) == 501
    assert rows[0]["result"]["protocolVersion"] == "2025-11-25"
    for i, row in enumerate(rows[1:]):
        assert row["id"] == i + 2 and not row["result"]["isError"]
        data = row["result"]["structuredContent"]
        assert data["declared_fuel"] == 800
        assert len(data["records"]) == 8
        assert all(v["amount"] == {"type": "int", "int": "42"} for v in data["records"].values())
        assert data["waves"] == [[f"t{i:02}" for i in range(start, start + (2 if adaptive else 4))] for start in range(0, 8, 2 if adaptive else 4)], data["waves"]
    return int(path.read_text().strip()), hashlib.sha256(proc.stdout).hexdigest()


if __name__ == "__main__":
    before, after = sys.argv[1:3]
    with tempfile.TemporaryDirectory() as directory:
        path = pathlib.Path(directory) / "rss"
        for i in range(5):
            b = measure(before, True, path)
            a = measure(after, True, path)
            f = measure(after, False, path)
            assert b[1] == a[1], (b, a)
            print(i + 1, b[0], a[0], f[0], a[1], flush=True)
