# Reconstruction 0.0.7 — portable C99 target
New implementation based on 0.0.6; not recovered original source. Source archive: Aeverix-reconstruction-0.0.7-source.zip, 34 files, 43075 bytes, CRC verified, SHA-256 187a93dd93df862b8b70ab3693e8fcd13bb903a36bb284aba5c7619a38438d30, Git blob 8c13937986ac91e2190775551961b0c7e899c1c6. ZIP delivered separately; binary transfer to GitHub not confirmed.

GenerateC99 and cmd/aevrix-c99 emit a standalone C99 translation unit containing an immutable bytecode image plus portable executor. No Go runtime needed by generated executable. Not direct native instruction lowering. Source data escaped as octal byte strings or byte arrays for long literals. Checked signed arithmetic including minimum integer division/remainder; typed calls, short-circuit and lexical scope, bounded logical steps, operand stack, recursion and output. Failed evaluation produces no partial stdout. No external bytecode loader. Generated C is trusted compiler output; logical limits are not OS sandboxing.

Validation in local Linux amd64 environment (Go 1.23.2, GCC 14.2.0, Clang, Node 22.16.0):
- 60 source cases; 57 compilable programs times two C compilers = 114 strict C99 builds with -pedantic-errors -Wall -Wextra -Werror and UBSan, 456 execution comparisons (four budgets per build), plus three generation-time refusal comparisons = 459 exact status/stdout/stderr comparisons against Go VM. Generated C deterministic for each tested compilable case.
- Go race test suite and go vet passed.
- WASI native parity 38/38; Linux isolation 25/25, including CPU spin terminated at 1.021 s wall time and 3 GiB virtual mapping denied.
- Example factorial generated, compiled with GCC and Clang, output 720. Example source SHA-256 e638495c779acd2d4692ea830c86ec54116d59d7e1137e61d84b6ac15ee3d788.

Initial strict GCC build detected misleading indentation; corrected. Long literals represented as byte arrays to avoid C99 literal length warnings. No performance benchmark or Windows/macOS C execution. C99 process does not inherit Go isolated worker resource limits. No OpenCL backend yet. No workflows, deployment or live Stripe operations.
