# Paired process resource benchmark

This offline Linux tool compares two trusted, locally built experimental workflow MCP executables, with identical flags, 12 distinct source programs, alternating typed and record workflows, alternating execution order, and identical expected values and complete stdout hashes. Defaults: five paired trials of 500 calls per executable, one worker, bound cache enabled, GOMAXPROCS=2, GOGC=100, GOMEMLIMIT=off. It writes raw samples, min/median/max, executable and workload SHA-256, wall time, GNU time peak RSS and user/system CPU seconds to a new JSON report. No automatic gain claim or statistical significance test.

From corebridge, run:
```sh
python3 -m unittest -v test_benchmark_process
python3 benchmark_process.py /path/to/baseline-mcp /path/to/candidate-mcp --output /tmp/aevrix-process-report.json
```

Build both binaries from separately verified source trees with the same Go toolchain. Use an idle machine and inspect paired samples and ranges. This tool does not authenticate Git provenance from executable hashes alone. It measures local process RSS, not aggregate cgroup memory, PSS, peak heap, LLM tokens or cloud billing. CPU measurements have GNU time resolution. The workload is synthetic and single-worker. Only run trusted executables.

## Evidence

Four Python unittest tests passed locally (5.916 seconds), including a real subprocess test using a synthetic Python MCP fixture with six successful measurement runs and rejection of an incorrect computed result. This validates the harness, not the AEVRIX engine. No real baseline/candidate MCP binaries were available in the terminal. No performance result, physical RAM reduction, cloud test or complete experimental regression claimed.
