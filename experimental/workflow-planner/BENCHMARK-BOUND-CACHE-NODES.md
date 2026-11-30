# Typed cache metadata reuse

Baseline 047ce775e515738b15510166d69fc52420f6bb42. BoundCache replaces container/list nodes and boxed entries with intrusive LRU nodes. Insertion reuses the last evicted metadata node; eviction clears the key, program and links. No returned BoundProgram is mutated or recycled. Source/schema/policy key, compilation serialization, accounting and adaptive capacity semantics are unchanged. Zero retention still clears the map and links.

## Evidence: isolated synthetic cache exercise only

Go 1.23.2 linux/amd64, AMD EPYC 9V74, GOMAXPROCS=2. Baseline cache file blobs cdf67489c7d03a964039b6f6f03d58c15ab0c108 and 94191ca23bbcfb0a241117071a0129b0c438af1d were reconstructed and verified using git hash-object. Candidate blobs 8076496c36b8f56dc998528c0cbcdc9640d49126 and 7443a51022eaff9fb884f10d17652ec30bdd602c. Both compiled against identical **stub** compiler/program types in an isolated Go module. Three synthetic tests on each variant (LRU/disable/re-enable, concurrent capacity updates, canonical schema/policy separation), race detector and vet passed. The stub is not the native compiler, VM or authorization implementation.

Five sequential before/after pairs, 150ms each, cycling 17 source keys through a 16-entry cache; empty input schema and stub compilation on every miss.

| Pair | Before ns/op | After ns/op |
|---|---:|---:|
|1|353.1|369.1|
|2|348.2|299.8|
|3|337.8|289.6|
|4|349.3|289.9|
|5|346.6|283.2|
|Median|348.2|289.9|

All runs: 256 to 144 B/op (-43.75%), 7 to 5 allocations/op (-28.57%). Median time -16.74%; ranges overlap, no significance test. These results are specific to synthetic cache churn, not real compilation, retained heap or peak RSS.

## Synthetic benchmark reproduction

Place the two cache files for each revision in separate temporary modules (go 1.23), with the following identical stub.go and benchmark_test.go. Do not include these stub types in the native engine.

```go
package core
import ("strings"; "errors")
const MaxBytes=65536
const MaxBoundInputs=16
const MaxCacheEntries=16
const MaxCacheSourceBytes=65536
const MaxCacheInstructions=65536
type Permissions struct{ AllowEmit bool }
type codefn struct{code []int}
type Program struct{ main []int; funcs []codefn }
type BoundProgram struct{ program *Program; source string; types map[string]string }
func boundName(s string) bool {if !strings.HasPrefix(s,"input_")||len(s)<=6||len(s)>64{return false};for _,c:=range s[6:]{if !(c>='a'&&c<='z'||c>='A'&&c<='Z'||c>='0'&&c<='9'||c=='_'){return false}};return true}
func PrepareBound(src string, types map[string]string, policy Permissions)(*BoundProgram,error){if !policy.AllowEmit{return nil,errors.New("denied")};return &BoundProgram{&Program{main:[]int{1}},src,types},nil}
```

```go
package core
import ("fmt"; "testing")
func BenchmarkEvict(b *testing.B){var c BoundCache;var keys [MaxCacheEntries+1]string;for i:=range keys{keys[i]=fmt.Sprintf("emit %d;",i)};g:=Permissions{true};for i:=0;i<MaxCacheEntries;i++{if _,e:=c.Get(keys[i],nil,g);e!=nil{b.Fatal(e)}};b.ReportAllocs();b.ResetTimer();for i:=0;i<b.N;i++{if _,e:=c.Get(keys[(i+MaxCacheEntries)%len(keys)],nil,g);e!=nil{b.Fatal(e)}}}
```

Build each with GOMAXPROCS=2 GOPROXY=off GOSUMDB=off go test -c -o cache.test; alternate binaries with GOMAXPROCS=2 and -test.run '^$' -test.bench '^BenchmarkEvict$' -test.benchmem -test.benchtime=150ms.

## Native engine validation pending

Added TestBoundCacheRecycledHandle and BenchmarkBoundCacheEvictionCompile, which use the actual native compiler and typed execution. The tests and benchmark have not been executed against the full tree: DNS resolution for github.com failed in the terminal, although the GitHub connector can update source files. Run go test -race -count=1 ./... and go vet ./... in nativecore; compare BenchmarkBoundCacheEvictionCompile on both exact revisions with the same benchmark file, Go version, CPU limits and workload. Then use the paired process RSS/CPU harness and exact-commit validator. No full native/MCP, RSS, cloud, or release acceptance claim.
