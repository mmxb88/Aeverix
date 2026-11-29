# Reconstruction 0.0.3 — internal bytecode VM, local evidence

New reconstruction, not original source. Go 1.23.2, Linux amd64, AMD EPYC 9V74. Source archive delivered separately: Aeverix-reconstruction-0.0.3-source.zip, 17,505 bytes, 15 files, ZIP CRC verified. SHA-256: a0bde957ae665a0a15667d045bc98cc49c6b2cb6fc3595796871d310bb91f44c. Git blob ID: 0e39d7f7f41008e48815446b6eee1f8d92f61113. No archive upload to repository confirmed.

## Features and results

- Internal compiler and stack VM, immutable compiled program reuse, checked arithmetic, conditional jumps, short-circuit logic, typed calls/returns, local scopes, logical step accounting and bounded recursion. No external bytecode loader or host calls.
- 48 existing engine cases compared with reference outputs, steps and error messages; 800 additional deterministic generated/budget comparisons; 8 additional edge programs. 640 concurrent successful executions and 640 deliberate budget failures with fresh isolated VM state.
- go test -race -count=1 -v ./... and go vet ./... passed. Three MCP test functions passed; CLI and MCP binaries built locally; both bytecode factorial examples returned 720, including an actual local stdio subprocess exchange.
- Reference engine stays default; CLI -engine bytecode and MCP engine argument opt in.

## Microbenchmark

Factorial of 12, Go benchmark, three 150 ms runs; median results:

| Mode | ns/op | B/op | allocs/op |
|---|---:|---:|---:|
| Reference parse and execute | 10498 | 11074 | 168 |
| Bytecode compile and execute | 14647 | 21590 | 218 |
| Precompiled bytecode reuse | 6947 | 9098 | 115 |

Precompiled reuse excludes compilation, unlike reference end-to-end. This is not a general speedup claim; one-shot bytecode is slower. Logical resource guards are not hard CPU/RAM/wall-clock isolation. WASM/C99/OpenCL, original native distribution and full commercial service still missing. No deployment or workflow added.
