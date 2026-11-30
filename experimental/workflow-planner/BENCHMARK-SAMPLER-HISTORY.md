# Direct historical sampler comparison

Baseline: a4665f89663168c64477f35ffd76e4dee7a73cf5 (before the first reader allocation optimization). Candidate: 3895384f1b9e346fc7cd9dd04dfae8f76edea696. This is a controlled sampler-only comparison, not a full experimental engine or MCP comparison. The identical common module comes from the reconstructed 0.0.29 source archive. The baseline adaptive.go blob is 4a17c8ac535342d0e05e76a77b3c999f5f30cbff. Candidate replaces adaptive.go with e7b956d806f7deb9c9d5feff35a5df0b3570e16b and adds mountinfo.go 664228860af037d2c2247d16d57677e7ef94ffb2, alternate_mount.go b459230f7cb5bef29a79624728031757bca32f36 and legacy_resources.go b2e760fadd64866c1ddc74e67d61e0336662b7e1. These hashes match the pinned GitHub files. Both trees use identical resource_bench_test.go d688cab27f3ef319293a37e050a04966179e184c. No other module files differ.

Go 1.23.2 linux/amd64, AMD EPYC 9V74, visible conventional v2 root, cpu.max 400000 100000, memory.max 4294967296, memory.high max, mountinfo 1223 bytes. GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=off LC_ALL=C, GODEBUG unset. Five alternating pairs. Each standalone process verified 30000 real SystemResources calls with known memory and identical CPU/worker decision of 2, for 300000 verified calls. Memory headroom itself varies and is not compared byte-for-byte.

| Round | Mode | RSS KiB | User s | System s | Wall s | ns/op | B/op | allocs/op |
|---|---|---:|---:|---:|---:|---:|---:|---:|
|1|before|7268|0.47|0.80|1.22|34477|10288|60|
|1|after|7180|0.35|0.84|1.13|44521|2480|30|
|2|after|7216|0.35|0.81|1.11|42528|2480|30|
|2|before|7180|0.37|0.82|1.15|40937|10288|60|
|3|before|7448|0.42|0.73|1.11|40154|10288|60|
|3|after|7100|0.34|0.76|1.06|44586|2480|30|
|4|after|7176|0.32|0.88|1.14|35541|2480|30|
|4|before|7196|0.43|0.69|1.09|42367|10288|60|
|5|before|7228|0.36|0.79|1.10|47418|10289|60|
|5|after|7280|0.30|0.90|1.16|43536|2480|30|

Median B/op 10288 to 2480 (-75.89%), allocs/op 60 to 30 (-50%). Direct comparison confirms the cumulative sampler allocation reduction. RSS median 7228 to 7180 KiB, ranges 7180–7448 and 7100–7280 KiB overlap; no reliable peak RSS reduction established. CPU total median 1.15 to 1.19 seconds; wall median 1.11 to 1.13 seconds. Microbenchmark latency median 40937 to 43536 ns/op. No speedup or CPU saving established. No statistical significance test, actual v1 test, cloud run, full engine regression or LLM/token/cost measurement.

## Reproduction

Prepare two identical local 0.0.29 module copies and replace only the four sampler files as specified above. Copy the exact resource_bench_test.go into both. Copy sampler_driver.go.txt to main.go in a separate directory with a Go 1.23 module requiring github.com/mmxb88/Aeverix/reconstruction/core v0.0.0 and a local replace to the selected module copy. Build both with GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off go build -trimpath. Build corresponding test executables using go test -c. Alternate before/after then after/before for five rounds, running:

```sh
export GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=off LC_ALL=C
unset GODEBUG
/usr/bin/time -f 'rss_kib=%M user_s=%U sys_s=%S wall_s=%e' ./sampler.bin 30000
./core.test -test.run '^$' -test.bench '^BenchmarkSystemResources$' -test.benchmem -test.benchtime=200ms
```

The driver deliberately fails on a host whose visible resource decision differs from this benchmark. It is a benchmark fixture, not production code.

Raw measurement log SHA-256 b61d21ce77c73b3e195b14dcfd7c422c37795037ff92927fc0ae2e966bd0c4e9.
Standalone executable SHA-256 before 8bc7e220f074e310210cd8b9760806366b0ba19bf1b2112910d34798adee4efa; after 0b520c72e7abed57babc995fd8a2f6712a9a58ce0d6b576c741862d62a37970c.
No public release, commercial or infrastructure change.
