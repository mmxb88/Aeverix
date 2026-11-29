# Reconstruction 0.0.8 — offline portable distributions

Local Go 1.23.2, Linux amd64. New reconstruction, not recovered original code. Source ZIP: 37 files, 47102 bytes, CRC verified. Three portable archives each contain three executables (CLI, MCP stdio, C99 generator), two examples, README, MCP configuration template and per-file checksum manifest. No MSI/PKG, signing, notarization or administrator install.

| Archive | Bytes | SHA-256 |
|---|---:|---|
| Aeverix-reconstruction-0.0.8-source.zip | 47102 | c474e9888b8679ec7bc92526478910b7fbf4871dd43828499d97b7620f08080a |
| AEVRIX-0.0.8-linux-amd64.zip | 6215156 | 1df7e6df7bbba180c84631da44312fb8fd3487ed4ce24e52f3aac2dd86a1b408 |
| AEVRIX-0.0.8-windows-amd64.zip | 5774265 | 2d7ce550adf3adb6f0e2cc367f142037d742f192f03753a5491b77e4f01f049b |
| AEVRIX-0.0.8-darwin-arm64.zip | 5287827 | d4099e6c6e4925c816efd9c43a564d8f18a4a68442f7a8c7281d265ea13a4380 |

Archives delivered separately; GitHub binary transfer not confirmed.

Validation: go test -race -count=1 ./... and go vet ./... passed. All 3 archive CRC and internal manifests verified; nine executable formats checked (ELF x86-64, PE32+ x86-64, Mach-O arm64). Fresh Linux ZIP extraction: reference and bytecode CLI output 720, C99 generated program compiled with strict GCC flags and output 720, 25 isolation/MCP assertions passed, CPU spin stopped in 1.033 s. Second Linux archive build byte-identical. Windows/macOS binaries cross-built only, not executed. Full C99/WASI parity suite not rerun this release.

OpenCL loader exists but clGetPlatformIDs returns -1001 (CL_PLATFORM_NOT_FOUND_KHR) with zero platforms. Added read-only platform diagnostic to source distribution, no kernel execution or GPU backend/speedup claimed. Deferred OpenCL acceleration until actual hardware/runtime validation. Existing CPU engines remain available; no silent GPU fallback.

Source includes scripts/package_release.py for offline builds and scripts/opencl_probe.py for diagnostic. Next priorities: actual MCP client interoperability, published distribution channel independent of GitHub Actions, signed/tested installers, commercial licensing integration. No workflow or deployment initiated.
