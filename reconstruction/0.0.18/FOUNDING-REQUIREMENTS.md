# Founding requirements — recovered user description

User supplied the beginning of the project (original V0.1.0 alpha description); this is a requirements reference, not original compiler source or a complete historical specification.

Aevrix Lang (`.aev`) is intended as a real programming language designed for AI agents, not a Python framework. Agents should generate, understand, execute, correct and optimize their code autonomously within strict security constraints. Modular architecture should avoid unnecessary complexity and latency.

| Inspiration | Intended strengths |
|---|---|
| Rust | Memory safety and performance |
| C/C++ | Native compilation and resource control |
| Python | Simplicity and AI ecosystem |
| Go | Concurrency and rapid compilation |
| TypeScript | Typing and ease of development |
| Julia | Scientific and numerical computing |
| Erlang | Resilience and distributed systems |
| SQL | Structured data manipulation |
| Zig | Optimization and execution control |
| WebAssembly | Portability and isolation |

The founding layers are AI agents (OpenAI, Claude, Gemini, Grok, local LLMs); structured syntax and static typing; bytecode compiler and optimization; permissions and isolation; diagnostics and traces; resource-limited runtime; Windows, Linux, macOS, cloud and WebAssembly targets. The first kernel was implemented in Go, with its own language syntax, compiler and VM. The supplied original example is preserved in `examples/original-alpha.aev`.

## Status in reconstructed 0.0.13

| Requirement | Status |
|---|---|
| Original example including assert | Tested unchanged, output 64 and approved |
| Own language syntax and bytecode VM | Present, expressions currently parsed using Go AST |
| Static typing | Incomplete; typed function calls and expression checks at runtime, not a static checker |
| Bytecode optimization | Checked integer fast path and cache; historical optimization parity unverified |
| Permissions | No host calls exposed, no configurable capability policy |
| Isolation and resource limits | Logical budgets and optional Linux process limits; not complete security sandbox |
| Debugging diagnostics and traces | Basic error strings; no structured source-span diagnostics or trace facility |
| Autonomous agent correction and optimization | MCP run/batch access; no verified autonomous repair/optimization loop |
| Platform targets | Linux execution tested; Windows/macOS cross-build only; WASI runtime port; cloud deployment unverified |
| Numerical, structured-data and distributed capabilities | Aspirations in founding description, not specified APIs or proven original functionality |

Next core priority: define and implement a static validation/type-checking path with diagnostics while preserving existing runtime compatibility; then capability policy and bounded traces. Continue dynamic WASM, SDK batch/Rust validation, OCI and original parity where supported by additional recovered evidence. Do not claim the original performance or complete feature parity. The founding V0.1.0 alpha name is historical; reconstruction numbering remains separate.
