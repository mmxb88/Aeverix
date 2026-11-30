# Private metered object interpreter

Baseline `5897d084971788778e956ead2ab42a44c43b47da` (static checker validated on Debian WSL2). Private entry point runNativeObjectProgram: parse once, check all statements and function bodies, authorize host output with existing policy, then execute that exact checked tree using the reference interpreter. No public Check/Compile/Run, bytecode, MCP, C99, WASM, cache, scheduler or commercial integration.

```
let order = {invoice: {amount: 42, currency: "CAD"}, approved: true};
assert order.approved;
emit order.invoice.amount;
```

The new evaluator constructs immutable objects through the existing nativeObjectBudget.build and resolves each selector through nativeObject.lookup. Fields evaluate in source order. A private fresh per-run budget is supplied by the trusted caller, from zero up to 4096 logical nodes and 1 MiB logical bytes. Per-object ceilings remain 16 fields, 8 levels, 256 nodes and 64 KiB logical bytes. Each constructed tree charges the complete logical cost before retained storage; nested children count again in parents, repeated aliases within new parents count per occurrence, no refunds. References to existing immutable handles and property reads do not allocate objects. No object host input/import, direct object output, lists inside objects, object equality or object function signature support.

Fuel uses existing reference semantics: one tick per statement and expression (including each object literal and selector), plus existing loop and traversal charges. Each field expression is evaluated and charged independently. No extra per-byte fuel; object byte/node limits bound construction separately. Cancellation is cooperative at existing ticks, before/after parsing/checking phase boundaries, before/after construction, and before returning success. Parsing/checking and bounded individual operations are not preemptible. Runtime faults, static errors, permission denial, invalid limits and cancellation return the zero Result, including zero output and zero steps; no external side effects are supported. Existing scalar public API remains on the legacy parser and never supplies an object budget. Logical accounting is not a claim of physical memory or CPU savings.

## Local validation pending

Existing approved local relay, exact clean SHA, original locks and isolation, Go 1.23.12, CPU 150%, memory 1280 MiB. From experimental/workflow-planner/nativecore:

```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNativeObjectInterpreter' .
go test -run '^$' -fuzz '^FuzzNativeObjectInterpreter$' -fuzztime=10s -parallel=2 .
go vet ./...
```

Expected: five top-level targeted tests, six named budget failure subtests, exact 8 ticks and 5 nodes/19 bytes for a two-level object and read, exact loop and alias accounting, cancellation including after output, zero Result on all failures, authorization including dead branches/functions, 32 concurrent isolated runs, scalar result/fuel parity, public rejection, fuzz and vet PASS. Then run the original full 21-step validator at the exact new SHA. Record raw logs, versions, exit codes, SHA256 and resource counters on separate evidence branch. No benchmark campaign, hosted runner, fee, merge, or commercial changes. Code and tests authored; execution not yet claimed. Next: private bytecode compiler and VM with identical accounting and differential tests.
