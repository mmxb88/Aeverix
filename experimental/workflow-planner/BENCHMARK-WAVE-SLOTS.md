# Compact per-wave staging

Baseline 0f739ab270e514dbedbb93079186b81b1dc9be2c; last fully Linux-validated engine 7cdae59dc8c160820de676ceeffbb5daf01eabd6. Combine each task's input map and result slot into one slice rather than two allocations. Use nil for zero bindings (the native decoder uses length and iteration only) and capacity hints for nonempty input maps. Preserve serial dependency validation before dispatch, independent per-task writes, completion barrier and publication only after all tasks succeed. The outcome slice remains separate, so returned outcomes do not retain staging inputs. No pooling, policy, wire format, cache or public API changes.

## Local isolated staging experiment

Go 1.23.2 Linux amd64, GOMAXPROCS=2. Temporary two-module reconstruction used the core.Value struct from the actual source, exact inline_wave.go (blob bddd3c9a9583c264dc096fe26a5be6fccd955071), and the exact two new files. TestWaveSlotsIsolation passed under race detection; go vet passed. Benchmark models the old and new allocation layouts, populating input maps, calling the actual runWaveTasks dispatcher, building mock scalar or single-field record results and checking input counts and result equality. Includes equal harness overhead (reflect.DeepEqual and a second expected record construction); no VM, actual dependency resolution, planner, full RunWave or MCP execution. 12 scenarios, 2 variants, 3 samples per variant (72 samples, 60ms each, grouped within each scenario). Medians:

| Workload | Width | Bindings/task | Before B/op | After B/op | Before allocs/op | After allocs/op | Before ns/op | After ns/op |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|typed|1|0|408|336|6|4|393.4|332.3|
|record|1|0|1744|1680|11|9|835.2|779.6|
|typed|1|1|1048|1024|7|6|507.1|495.1|
|record|1|1|2384|2368|12|11|989.1|958.6|
|typed|1|16|5206|3090|9|6|1882|1179|
|record|1|16|6541|4434|14|11|2852|1691|
|typed|4|0|1280|1072|22|17|3513|2425|
|record|4|0|6656|6448|42|37|8778|9475|
|typed|4|1|3840|3824|26|25|4169|4331|
|record|4|1|9216|9200|46|45|9024|10168|
|typed|4|16|20470|12088|35|25|13394|11076|
|record|4|16|25851|17468|55|45|13641|12526|

Allocation counts fell in all modeled scenarios. Timing mixed for small parallel workloads; no general speedup or significance claim. At width four with 16 bindings per task, 20470 to 12088 B/op for typed staging and 25851 to 17468 B/op for record staging. These are not process memory measurements. Raw local benchmark log SHA-256 758f3e5911ad3b6816d11ee86a8e8180acc8c8c1597d26594da75c2e604f48ec.

Tested helper/test blobs: 880eafcc93533af0fef55c9ddf000ff2b5329964, b6458d0347c7b2ecd5887a314156789013b4792f.

## Reproduce and validate

Within corebridge: GOMAXPROCS=2 GOPROXY=off GOSUMDB=off go test -race -v -run '^TestWaveSlotsIsolation$'; go vet ./...; GOMAXPROCS=2 go test -run '^$' -bench '^BenchmarkWaveSlots$' -benchmem -benchtime=60ms -count=3. For integration, also run TestWaveSlotsRecordNative and existing typed/record native tests, full validator and paired workflow/process benchmarks. The new native regression and changed full RunWave integration have not been compiled/executed in the local terminal because private checkout failed DNS resolution. Dot's verified reconstructed checkout can be used. No physical RSS or cloud cost claim; no commercial changes.
