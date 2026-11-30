#!/usr/bin/env python3
"""Local stdio smoke: identical responses with and without host-owned cache."""
import argparse
import json
import os
import subprocess
import time


def request(i, method, params=None):
    r = {"jsonrpc": "2.0", "method": method}
    if i is not None:
        r["id"] = i
    if params is not None:
        r["params"] = params
    return r


def tasks(tool):
    a = {"id": "source", "code": "emit 6;", "fuel": 100, "depends_on": []}
    b = {"id": "sink", "code": "emit input_x * 7;", "fuel": 100,
         "depends_on": ["source"]}
    if tool == "aevrix_recordflow":
        a.update(fields=[{"name": "value", "type": "int"}], bindings=[])
        b.update(fields=[{"name": "value", "type": "int"}],
                 bindings=[{"name": "input_x", "from": "source", "field": "value"}])
    else:
        a.update(output_type="int", bindings=[])
        b.update(output_type="int", bindings=[{"name": "input_x", "from": "source"}])
    return [a, b]


def run(binary, cache, allow, count):
    args = [binary, "--workers=2", "--fuel=200", "--output-bytes=100"]
    if allow:
        args.append("--allow-emit")
    if cache:
        args.append("--bound-cache")
    rows = [request(1, "initialize", {"protocolVersion": "2025-11-25"}),
            request(None, "notifications/initialized"), request(2, "tools/list")]
    for i in range(count):
        tool = ("aevrix_typedflow", "aevrix_recordflow")[i % 2]
        rows.append(request(i + 3, "tools/call", {"name": tool,
                            "arguments": {"tasks": tasks(tool)}}))
    payload = "".join(json.dumps(r) + "\n" for r in rows)
    start = time.monotonic_ns()
    done = subprocess.run(args, input=payload, text=True, capture_output=True,
                          timeout=60, check=True, env={**os.environ, "GOMAXPROCS": "4"})
    elapsed = time.monotonic_ns() - start
    if done.stderr:
        raise AssertionError(done.stderr)
    replies = [json.loads(r) for r in done.stdout.splitlines()]
    assert len(replies) == count + 2
    assert replies[0]["result"]["protocolVersion"] == "2025-11-25"
    assert {r["name"] for r in replies[1]["result"]["tools"]} == {
        "aevrix_workflow", "aevrix_dataflow", "aevrix_typedflow", "aevrix_recordflow"}
    for i, r in enumerate(replies[2:]):
        assert r["id"] == i + 3
        result = r["result"]
        assert result["isError"] is (not allow)
        if allow:
            data = result["structuredContent"]
            if i % 2:
                value = data["records"]["sink"]["value"]
            else:
                value = data["values"]["sink"]
            assert value["type"] == "int" and value["int"] == "42"
        else:
            assert "structuredContent" not in result
    return replies, elapsed / 1e6


def main():
    p = argparse.ArgumentParser()
    p.add_argument("binary")
    p.add_argument("--count", type=int, default=500)
    p.add_argument("--rounds", type=int, default=5)
    a = p.parse_args()
    assert a.count > 0 and a.rounds > 0
    for i in range(a.rounds):
        results = {}
        for cache in ([False, True] if i % 2 == 0 else [True, False]):
            results[cache] = run(a.binary, cache, True, a.count)
        assert results[False][0] == results[True][0]
        print(f"round={i+1} fresh_ms={results[False][1]:.3f} cached_ms={results[True][1]:.3f} calls_per_mode={a.count} parity=ok")
    for cache in (False, True):
        run(a.binary, cache, False, 2)
    print("permission_denial=ok")


if __name__ == "__main__":
    main()
