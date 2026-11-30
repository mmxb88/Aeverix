#!/usr/bin/env python3
"""Exercise misses with unique upstream source, retaining exact MCP parity checks."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--probe", type=Path, required=True)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--count", type=int, default=1500)
    parser.add_argument("--rounds", type=int, default=7)
    a=parser.parse_args()
    spec=spec_from_file_location("exact_process_benchmark", a.probe)
    benchmark=module_from_spec(spec)
    spec.loader.exec_module(benchmark)
    base_workload=benchmark.workload

    def churn(count):
        rows=[json.loads(line) for line in base_workload(count).splitlines()]
        invoked=0
        for row in rows:
            if row["method"] != "tools/call":
                continue
            args=row["params"]["arguments"]
            # Unique, valid literal upstream each request; it changes code/key
            # but not the two task results validated by the original benchmark.
            args["tasks"][0]["code"]=f"let unique_request = {invoked};\\n".replace("\\n","\n")+args["tasks"][0]["code"]
            invoked+=1
        if invoked != count:
            raise RuntimeError("incorrect churn request count")
        return ("\n".join(json.dumps(x,separators=(",",":")) for x in rows)+"\n").encode()

    benchmark.workload=churn
    result=benchmark.compare(a.before,a.after,a.count,a.rounds)
    result["workload_type"]="unique upstream source on every MCP request; original response assertions"
    with a.output.open("x") as out:
        json.dump(result,out,indent=2)
        out.write("\n")


if __name__=="__main__":
    main()
