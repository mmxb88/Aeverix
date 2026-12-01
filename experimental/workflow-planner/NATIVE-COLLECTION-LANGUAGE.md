# Private homogeneous collections in the language

Parent e98dffd9dc737b0c7bd6ef6ca9ad6540ec8dfdbb (private output candidate; validate its ancestors first). Reuses the bounded constructor and at accessor from the independent collection library 13e5d4219abecee3e200fe8eafa6bd08b9ef069d; filter is deliberately not imported yet. Four private builtins: object_list(1..64 homogeneous object rows), object_list_at(list,int), object_list_count(list), object_list_nodes(list). No empty list syntax yet (requires explicit row type); no lists inside objects, nested lists, list equality, direct emission, public Value/ABI/MCP changes or collection JSON output. Structural list types are distinct from object schema keys. Existing local function names retain precedence, and public check/compiler remain gated. Append one private opcode preserving previous opcode values. Both engines invoke the same bounded runtime implementation; runtime derives first-row schema and revalidates all rows. This adds temporary schema work, not claimed optimized. Constructor charges each row once in fuel beyond ordinary AST expression ticks, plus one list node and full logical tree per occurrence including aliases. At/count/nodes use call and argument ticks only; at aliases an immutable row. Bounds: 64 rows, 2048 nodes, 256 KiB logical bytes plus execution cumulative bounds. No source-controlled host callbacks.

Example:
    let xs = object_list({v:1},{v:2});
    emit object_list_count(xs);
    emit object_list_at(xs,1).v;
    emit object_list_nodes(xs);

Expected outputs 2, 2, 5. Derived fuel 19; cumulative object budget 9 nodes/36 bytes. For n one-field objects in the same pattern, fuel 13+3*n, budget 4*n+1 nodes and 18*n bytes. Not executed.

Four tests prepared: exact fuel/object boundaries, malformed calls/types/indices and permissions, 128 exact-size engine cases, nested alias fixture, 12 cancellation checks and 640 concurrent calls. No compile, tests, fuzz, vet or performance result claimed. Parent chain JSON export/import, corrected bindings/queries and private output must pass first. Current CPU/RAM PC queue remains untouched.

PC-only after distinct SHA approvals using existing four locks and offline WSL2:
```sh
cd experimental/workflow-planner/nativecore
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNative(CollectionLanguage|Object)' .
go vet ./...
```
Then original 21-step validator. No new PC job, remote test, GitHub Action, fees, benchmark repeats, merge or commercial change.
