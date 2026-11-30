# Native engine profiling gate

Validated Linux reference: 490979dc7aeea0a32c08ea8d4b884c7514eaa39c. Independent evidence: [validation report](https://github.com/mmxb88/Aeverix/blob/a02c3a0ce6e046ebb9cc336c6367a1b40a8f07a1/experimental/workflow-planner/validation-evidence/490979d/README.md). That report found no demonstrated full MCP process RSS/CPU/wall-time gain despite lower allocation counts. Attribute hot spots before changing the engine again.

Use the new profile_engine.py from a trusted checkout, with an exact clean worktree for the target commit (the script can be outside the target checkout):

```sh
python3 experimental/workflow-planner/profile_engine.py --repo /path/to/clean/worktree --commit 490979dc7aeea0a32c08ea8d4b884c7514eaa39c --output /tmp/aevrix-profile-490979d
```

Offline Go build, typed and record cached workflow benchmarks, separate CPU and heap runs. The heap profile collects every allocation (memprofilerate=1); this instrumentation changes execution cost. Profiles contain cumulative allocated bytes/objects and live heap bytes/objects at profile time, not peak physical RAM. CPU samples include benchmark harness overhead. Do not use the instrumented timing as a performance comparison. Use the existing paired process benchmark for RSS and CPU measurements without profiling instrumentation. Inspect both flat and cumulative function attribution. Keep profiles and binaries private.

## Local tool validation

Go 1.23.2 Linux amd64. Ran the script against a temporary clean Git repository containing a real Go benchmark fixture with the same benchmark names and a 256-byte heap allocation per iteration. All four profiling runs and ten pprof top reports completed. Verified SHA-256 for all 21 manifest entries. The allocation report attributed the workload to the fixture function. Wrong SHA, dirty tree, output inside checkout and existing output directory were rejected. Script Git blob 8e6e558a0b55115975d4f3e71e8d1f513628e121; SHA-256 ebf6a4e6c121d5530d9589e62de279e8c6bc7d656c5b081d298f207c006441cc.

This validates the profiling tool on a synthetic workload, not the AEVRIX engine. The current terminal cannot resolve github.com; the Dot's complete reconstructed snapshot can be used for actual profiling. No engine source or public/commercial release changed. No performance gain claimed.
