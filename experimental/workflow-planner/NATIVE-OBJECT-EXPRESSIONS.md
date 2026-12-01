# Experimental object expression syntax — private parser stage

Baseline `ca7ba3fd3fa014d6d2d990f2ce34385958ed491b`. This change adds a private opt-in parser entry point, not an executable language feature. Examples of accepted syntax:

```
let order = {invoice: {amount: 40 + 2}, approved: true};
emit order.invoice.amount;
if ({ok: true}).ok { emit 42; }
```

Grammar: object literals use braces, named fields and colon separators, commas between fields, optional trailing comma, and may be empty. Values are existing expression syntax or nested literals. Field selectors use dots. Parentheses are required around an object literal in a block header to distinguish the statement's opening brace. Field names must satisfy existing ASCII object naming rules and the current Go expression parser's identifier syntax (Go keywords are not yet supported). Duplicate fields and positional elements are rejected. The scanner enforces 8 nested object braces, the original source/expression limits, and the AST validator enforces 16 fields per literal. Semantic object depth, total nodes, bytes, types and budgets are NOT established by these syntactic checks.

The current Go AST is used strictly as a syntax carrier. Private parsing transforms opening literal braces into an anonymous empty struct composite literal prefix and verifies the resulting AST; Go compilation is never invoked on this syntax. Legacy parsing remains the default. Public Check, Compile, Run, MCP, bound inputs, C99 and WASM must not accept object syntax until checker and execution integration are complete. There is no cache/default or commercial change.

## Local acceptance (pending)

Use the existing approved local relay, exact clean commit, offline Go dependencies and local locks. On Debian WSL2 run from experimental/workflow-planner/nativecore:

```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNativeObjectProgramSyntax' .
go test -run '^$' -fuzz '^FuzzNativeObjectProgramSyntax$' -fuzztime=10s -parallel=2 .
go vet ./...
```

Then run the existing 21-step full validator for the new exact SHA using its documented arguments. Preserve raw logs, manifest, environment, hashes and any failure. Do not repeat the completed MCP performance campaigns. No hosted runner, fee, release or merge. The Go AST representation was checked using a small standalone standard-library probe on Linux; the actual new AEVRIX tests and full validator have not yet run. Next: private static type checking and path resolution using existing immutable schema helpers, then separately metered interpreter and bytecode parity.
