# Private bytecode compiler and VM for native objects

Baseline `cb14720a6e2197ef4877e06d5b97500c0d4d55b6` (private reference interpreter validated locally). Adds two opcodes at the end of the existing enumeration: object construction from source-order field values and immutable names, and exact property selection. Existing opcode numbers, public syntax and backend image generation remain unchanged. The private compiler parses, checks and authorizes the same AST before lowering. The private compiled wrapper is not returned by public Compile, stored in caches or serialized. Legacy execution lacks an object budget and rejects these opcodes if encountered.

Each expression/statement retains the reference fuel tick; building an object or selecting a property does not add a second tick. Construction uses nativeObjectBudget.build with the same full-tree cost and bounds as the reference, clears consumed operand stack slots, and checks cancellation immediately before and after construction. Selection uses nativeObject.lookup. All errors return zero Result. Compiled code may be reused by private trusted callers, with a fresh VM and object budget per execution; authorization applies to the policy at compilation. No public loader, object host inputs, direct object output, equality or object signatures. The existing bytecode and stack bounds still apply. Cancellation is cooperative; compilation adds phase-boundary checks, so identical wall-clock cancellation timing is not promised. Logical budget parity is not a physical RAM claim.

## Local validation (pending)

Exact approved clean SHA, existing Debian WSL2 nonprivileged isolated relay and four locks, Go 1.23.12, CPU 150%, memory 1280 Mio. From experimental/workflow-planner/nativecore:

```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNativeObjectBytecode' .
go test -run '^$' -fuzz '^FuzzNativeObjectBytecode$' -fuzztime=10s -parallel=2 .
go vet ./...
```

Expected: six targeted tests, 768 fuel-sweep comparisons, 600 seeded generated comparisons plus object-budget boundary comparisons, exact output/fuel/errors including 42 with 8 ticks/5 nodes/19 bytes, no partial result, public rejection, cancellation at deterministic polling points in both engines and prepared VM, 32 concurrent workers reusing one compiled program (320 successful + 320 rejected calls), fuzz and vet PASS. Then run the original 21-step validator for the exact new SHA, retaining logs, manifests, hashes, and resource counters on separate evidence branch. No completed cache benchmark repetition, hosted runner, fee, merge, release or commercial changes. Tests are authored, not yet executed. No performance claim.
