# Public compile boundary — defensive correction

Original failed candidate eac5ae473b7105ec1a834dfa62938a8827b2663e is unchanged and must not be promoted. Local evidence: https://github.com/mmxb88/Aeverix/tree/3d7e507e2b5ea903ddddaf79d704c0dace23c022/evidence/pc-wsl2/2026-12-01-eac5ae4 . 62 targeted tests passed, 1 failed at native_collection_language_test.go:53; original full validation and vet not run. The failing scalar-argument call was parsed by the public compiler as an ordinary local-function call; Compile intentionally defers ordinary undefined-function errors until execution. The finding does not establish successful execution of a private operation.

New shared guard rejects direct/unparenthesized private builtin names (including parenthesized callee spelling) unless the program declares that name as a local function. Apply before public checkTypes and before public compileStatements lowering; private modes bypass the guard. Traverse all syntactic branches, unused functions and nested expressions, including otherwise deferred expressions. Existing parser prohibition on object literal syntax stays in place; no full static checking added to Compile, no change to public interpreter's historical deferred error semantics, no new global reserved names. No runtime/private permission or opcode changes. Strings, comments and variables with similar names are unaffected. Narrow guard is not a general sandbox audit. Additional AST traversal cost unmeasured.

## Validation plan — NOT EXECUTED

Keep original failing test and all original tests unchanged. Four new root tests: 12 private names x 7 call contexts, matching Check/Compile error and nil public Program; all 12 names with valid local forward declarations including private engine parity; ordinary deferred errors and literal/variable/comment compatibility; bound checker/compiler and both caches fail closed, private collection execution remains available. No tests run outside owner's PC. Existing WSL2 relay, four locks, exact SHA approval, isolated network, UID 995, Go 1.23.12, CPU 150%, RAM 1280 Mio, read-only checkout. Stop on first failure.

From the exact approved checkout, in experimental/workflow-planner/nativecore:
```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^(TestNative(Collection|Object|PublicBoundary)|TestBytecode|TestCache|TestBoundCache)' .
go vet ./...
```

Then from root, execute original 21-step validator with the exact new SHA and a fresh evidence directory:
```sh
python3 -I experimental/workflow-planner/validate_branch.py --repo "$APPROVED_CHECKOUT" --commit "$APPROVED_SHA" --output "$NEW_EVIDENCE_DIR"
```
Capture exit statuses, race counts, cgroup CPU/RAM/OOM/swap, hashes and exact checked tree. No historical benchmark rerun. Parent chain was tested as part of original failed checkout, not individually approved as separate validated checkouts; do not retroactively claim them validated. No promotion, merge, GitHub Actions, fees, remote tests, or commercial changes.
