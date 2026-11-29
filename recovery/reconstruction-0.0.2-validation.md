# AEVRIX reconstruction 0.0.2 — local validation

New reconstruction, not recovered original source. Built from the 0.0.1 archive in an isolated Linux environment, using Go 1.23.2 (linux/amd64).

- Named top-level functions with typed parameters and return values: int (signed 64-bit), bool, string.
- Direct and mutual recursion, forward calls and early return.
- Runtime type and arity checking; function-local parameter/binding scope.
- 16 parameters maximum; 32 active calls maximum (including argument evaluation); shared instruction budget up to 10,000. Source/output limits 64 KiB each, nesting limit 64.
- No host access. Logical execution bounds do not establish hard CPU, memory, or wall-clock isolation.

Validation performed locally: 48 engine subtests (22 existing, 26 new), two MCP test functions, race detector and Go vet passed. Both CLI and MCP executables compiled. CLI factorial result 720; local MCP stdio subprocess returned 720 and rejected unbounded recursive calls.

Archive: Aeverix-reconstruction-0.0.2-source.zip
SHA-256: bd23a356d8a6b50e72ef2088606c945b5ad6bddcffe7c9a98f0bc561421dfb4b
Git blob: 00833e1906c647bd244302e943a6ec3139d813db

The archive was created and checked locally and is supplied to the owner in ChatGPT. Binary transfer through the available connector could not be completed; this report is not the source archive. The prior 0.0.1 ZIP remains in this repository.

No original compiler, VM, WASM/C99/OpenCL backends, production Stripe service or original installers recovered in this step. No deployment or GitHub Actions requested or triggered.
