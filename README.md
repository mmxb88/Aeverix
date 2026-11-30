# AEVRIX

AEVRIX is a reconstructed, resource-aware language and local execution runtime for AI agents. Its public MCP server runs as a local **stdio** subprocess. The original engine and the reconstructed releases are distinct; results below apply only to the named builds.

## Release status

| Distribution | Status |
| --- | --- |
| Previous public MCP | [npm `aeverix-mcp@0.0.9`](https://www.npmjs.com/package/aeverix-mcp/v/0.0.9) · [Official MCP Registry entry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.mmxb88%2Faeverix/versions/0.0.9) · npm `latest` fallback · MIT, with Go notices |
| Private engineering baseline | [0.0.28 at the validated merge](https://github.com/mmxb88/Aeverix/tree/197613238c4446504ff8031f1df2a207f7478ba0/reconstruction/0.0.28) · not a public npm release |
| Public MCP 0.0.29 | [npm `aeverix-mcp@0.0.29`](https://www.npmjs.com/package/aeverix-mcp/v/0.0.29) (`next`) · [official MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.mmxb88%2Faeverix/versions/0.0.29) (active) · MIT core, no Professional |
| Professional | Separate private commercial preview. No Professional components in the public package; no live checkout enabled. |

The private 0.0.29 archive independently installed offline with scripts disabled (SHA-256 `08f66c7fba41cfd778c9db3985bcee0f72b8ab9920cdfe4120b76b617c2efe71`). MCP SDK 1.32.2 initialized version 0.0.29, listed `aevrix_batch`, `aevrix_check`, `aevrix_run`, and verified that output is denied by default and `42` is returned with the host's explicit `--allow-emit` grant. The official publisher's `validate` command accepted the matching `server.json`. These checks were performed on the private, `UNLICENSED` distribution and do not publish or relicense it.


## Professional 0.0.36 — direct Stripe Sandbox acceptance

On November 29, 2026 at 17:58 UTC, the original `python -m server.acceptance` from commit `b99130f580b6e627fae0cd95b09c22a640a4ab51` exited `0` on Windows. The sanitized report returned `status: ok`, `mode: sandbox`, `transport: stripe_https_get`, and 17 read-only Stripe API calls. It verified the existing USD 19 Checkout, paid entitlement, activation, Ed25519 licence signature, archive integrity (SHA-256 `2c05a7bdd3a4a7e1605688a086105a2ade394c0cd22064033027611592ae8195`), and local revocation. The runner used a temporary registry and loopback delivery. This closes the direct authenticated transport gate for the initial payment only. Externally hosted delivery, webhook processing and hosted renewal remain unverified. No live payment or Stripe write.

## Install the public MCP core

Use a supported Node.js LTS release (the package declares Node.js 18 or later). The package bundles Linux x64, Windows x64 and macOS ARM64 executables. The public runtime smoke test was executed on **Linux x64**; the presence and integrity of the other binaries are not a claim of native runtime testing.

```sh
npm install --ignore-scripts --save-exact aeverix-mcp@0.0.29
```

If a registry edge returns `404` during propagation, download the [official npm tarball](https://registry.npmjs.org/aeverix-mcp/-/aeverix-mcp-0.0.29.tgz?download=1), verify its SHA-256 against the checksum below, then run `npm install --ignore-scripts ./aeverix-mcp-0.0.29.tgz`. The tarball path was independently retrieved, matched, and installed without credentials. The pinned npm install by package name also succeeded from an empty directory and cache after propagation.

Point your local MCP client's stdio command at the installed launcher, using the absolute installation path and a Node executable accessible to the client. For [Claude Desktop](https://modelcontextprotocol.io/docs/develop/connect-local-servers), merge this entry into the existing configuration:

```json
{
  "mcpServers": {
    "aevrix": {
      "command": "node",
      "args": ["/absolute/path/node_modules/aeverix-mcp/launcher.cjs"]
    }
  }
}
```

For [VS Code](https://code.visualstudio.com/docs/agent-customization/mcp-servers), use the equivalent stdio entry in its MCP configuration:

```json
{
  "servers": {
    "aevrix": {
      "type": "stdio",
      "command": "node",
      "args": ["/absolute/path/node_modules/aeverix-mcp/launcher.cjs"]
    }
  }
}
```

Replace the example path; on Windows use a Windows path with escaped backslashes in JSON. These are client configuration examples, not a claim of testing either graphical client. Verify the connection by listing `aevrix_batch`, `aevrix_check` and `aevrix_run`. Language output is denied by default. To run a trusted known-answer demo, add `--allow-emit` after the launcher path in the host configuration, then invoke `aevrix_run` with `{"code":"emit 6 * 7;"}`. The result is `42`; tool input cannot grant the permission.

## First five minutes — verified examples

[Quickstart guide](docs/quickstart/README.md) · [Node.js smoke script](docs/quickstart/verify-mcp.cjs) · [Test log](docs/quickstart/TESTS.txt). A fresh offline installation of the retained **private** 0.0.29 tarball passed 19 known-answer checks on Linux x64 / Node 22.16.0: default-deny and explicit host grant, tool discovery, static checking, exact typed int64/list/bool results, automatic repeat, ordered batch and atomic failure. Launch evidence files matched all nine recorded checksums; public release binary parity is documented above, not independently retested from the public registry in this session. No new engine version, public deployment, expense or billing change. The website 0.0.29 update remains a separate draft [PR #17](https://github.com/mmxb88/Aeverix/pull/17).

## Reproducibility and limits

- **Public 0.0.29:** npm SHA-256 `8d5826af0e915e0c45b8492dcbf86fcfa3286a0f68bf38e9e8e889734ca09d8f`, downloaded anonymously and byte-identical to the verified release archive. The three native binaries, launcher, binary manifest and Go notices are unchanged from the tested private candidate. Only package metadata, package README and MIT license were changed for distribution. A clean installation from the downloaded artifact and the official MCP SDK passed on Linux x64; emit was denied without a host grant and returned `42` with it. Source repository and Professional remain private.

- **Public 0.0.9:** independently retrieved npm archive SHA-256 `0d39cbdaf0170515616cc1cea91157df93340980198c56d0d762056cf61ff3b0`. Registry integrity and the internal hashes of all three executables matched. A clean install and the official TypeScript MCP SDK 1.32.2 exercised initialization, tool listing and one known-answer execution on Linux x64.
- **Private 0.0.28:** the checked-in [validation report](recovery/reconstruction-0.0.28-validation.md) identifies the exact source tree and archive hashes. It records 420 differential comparisons, 64 concurrent cache checks, 54 integration assertions repeated on the native and offline npm paths, and passing Go race and vet checks. The optional engine-selection heuristic chooses reference or bytecode from syntax; these results do not establish speedups, hard OS memory isolation, or non-Linux runtime parity.
- **Scope:** evidence for a private build does not transfer to the public npm release. The public core license is recorded inside the exact distributed package; nothing on this page changes licensing for other artifacts in this repository.

## Development and recovery history

Ce dépôt privé contient les fichiers récupérés du projet original AEVRIX après la suspension de son compte GitHub. Il ne constitue pas une restauration intégrale du moteur.

- `professional/0.1.3-pre/` : neuf fichiers originaux du prototype Capacity Advisor, vérifiés par empreinte Git.
- `archives/` : archive ZIP originale, SHA-256 `2c05a7bdd3a4a7e1605688a086105a2ade394c0cd22064033027611592ae8195`.
- Le moteur Go, son historique Git, les binaires natifs et le site original restent à récupérer depuis les sauvegardes locales ou un export autorisé.

Le prototype est une édition de prévisualisation Sandbox, pas un produit commercial finalisé. Aucun secret Stripe, aucune configuration client privée et aucun workflow GitHub Actions ne sont importés. Tests à exécuter localement. Ne pas activer le déploiement automatique.

## Récupération complémentaire

Voir [l'inventaire de récupération](recovery/README.md) pour les dépendances Stripe et les fragments Go historiques. Le module Professional a réussi 46 tests locaux ; la distribution Go complète reste à retrouver. Aucun workflow ajouté.

Additional historical billing and Stripe lookup sources are preserved in `recovery/legacy-go/`; provenance and missing native distribution reference are documented in the recovery inventory. Original Go engine and full build remain unavailable.

Protected download handler, delivery tests and administrative invitation command/tests have been archived in `recovery/legacy-go/`. They are not yet a buildable server; original compiler and full history remain missing.

Additional historical licence acceptance and archive tests (3 files) are preserved in the recovery inventory. No new Go test execution or complete engine recovery is claimed.

## Original engine recovery

See [local recovery instructions](recovery/LOCAL-RECOVERY.md) and the read-only `recovery/find_original.py` discovery utility. Seven retained archives checked; 46 Professional tests rerun successfully. No original engine found in the retained archives.

## Reconstruction 0.0.1 — separate from original recovery

Historical conversations recover the documented syntax (`let`, `emit`, `if/else`), typed function intent, bounded execution, MCP and native targets, but not the original engine source. A new Go reference interpreter and minimal MCP stdio adapter were built and tested locally. The verified archive `archives/Aeverix-reconstruction-0.0.1-source.zip` contains all nine source/documentation/test files; SHA-256 `bcbf5c3b86f01382a90d7d293d2e21098dfbe0a818dd4ceb1b34069d941c7d68`. Go 1.23.2: 22 engine subtests plus two MCP test functions passed with race detector; go vet, CLI and stdio smoke tests passed. Professional 0.1.3-pre independently passed 46 Python tests. This new implementation is not the original VM, native backends, scheduler or full MCP implementation. Original performance claims do not apply. No workflows, deployment or live Stripe actions.

## Reconstruction 0.0.2 — local evidence

Typed functions and bounded recursion have been implemented and tested locally. See [validation record](recovery/reconstruction-0.0.2-validation.md). The source ZIP is supplied separately; the repository still holds the 0.0.1 source archive until the verified 0.0.2 binary transfer is completed.

## Reconstruction 0.0.3 — machine virtuelle bytecode

New internal bytecode compiler and VM tested locally. 48 historical differential cases, 800 additional generated/budget comparisons, concurrent reuse tests, three MCP test suites, race detector and go vet passed. Reference remains default; precompiled reuse is faster in the measured factorial microbenchmark, but one-shot compile-and-run is slower. See [validation record](recovery/reconstruction-0.0.3-validation.md). The new source archive is delivered separately; its binary transfer to GitHub is not confirmed. This is not recovered original code. No workflows or deployment.

## Reconstruction 0.0.4 — optimisation et cache borné

Checked native integer arithmetic, 121644 independent oracle comparisons, bounded per-session LRU for repeated MCP bytecode executions, race detector, go vet and real CLI/MCP subprocess tests passed locally. Precompiled reuse median 6550 -> 5560 ns/op in a fresh before/after factorial microbenchmark, 115 -> 70 allocations/op. Logical cache bounds are not hard CPU/RAM isolation. See [validation record](recovery/reconstruction-0.0.4-validation.md). The source ZIP is delivered separately; upload not confirmed. No workflow added or deployment initiated.

## Reconstruction 0.0.5 — limites noyau Linux (optionnelles)

Fresh isolated child with 1s CPU, 2 GiB virtual address space (not RSS), 2s parent deadline, bounded transport and one concurrent worker. 25 local integration assertions, Go race tests and go vet passed. Linux amd64 only for isolated mode. Windows amd64 and macOS arm64 CLI cross-builds succeeded without execution. No security sandbox or performance claim. See [validation record](recovery/reconstruction-0.0.5-validation.md). The 0.0.5 source ZIP is delivered separately; repository binary upload is not confirmed. No workflows or deployment.

## Reconstruction 0.0.6 — exécution WebAssembly / WASI

Go engines ported to WASI Preview 1. 38 native/WASI parity checks, full Go race suite, go vet and 25 Linux isolation assertions passed. Repeat WASM build byte-identical in local environment. See [validation record](recovery/reconstruction-0.0.6-validation.md). Not direct AEVRIX-to-WASM code generation or a complete sandbox. Sources and executable delivered separately; binary upload not confirmed. No workflows or deployment.

## Reconstruction 0.0.7 — cible C99 portable

Generated standalone C99 bytecode image and executor. 60 source cases, 114 strict GCC/Clang UBSan builds, 459 exact comparisons against Go VM; Go race/vet, 38 WASI and 25 Linux isolation checks passed locally. See [validation record](recovery/reconstruction-0.0.7-validation.md). Not native instruction lowering, hard sandboxing or original source. ZIP supplied separately; binary upload not confirmed. No workflow or deployment.

## Reconstruction 0.0.8 — distributions portables hors CI

Three offline ZIP distributions, nine executable formats verified. Linux archive executed successfully from fresh extraction, 25 isolation/MCP checks, strict C99 smoke, Go race/vet passed; repeat Linux build byte-identical. Windows/macOS cross-built only. OpenCL probe returned -1001 with zero platforms; GPU acceleration deferred, not claimed. See [validation record](recovery/reconstruction-0.0.8-validation.md) for checksums and limits. New artifacts supplied separately; GitHub binary upload not confirmed. No workflow or deployment.

## Reconstruction 0.0.9 — candidat MCP npm hors ligne

Offline npm pack/install with bundled native MCP servers, checksum-verifying launcher and stricter MCP input schema. 46 independent Linux JSON-RPC integration assertions, Go race/vet passed. Official SDK unavailable (DNS), no public registry validation or publication. Proposed names not reserved. See [validation record](recovery/reconstruction-0.0.9-validation.md) and [candidate manifest](recovery/reconstruction-0.0.9/server.json). Archives supplied separately; complete binary transfer not confirmed. No workflow or deployment.

## Prépublication npm et MCP Registry (0.0.9)

- Archive candidate `aeverix-mcp-0.0.9.tgz` vérifiée : SHA-256 `dc411ebfcb2433251495592da3723559c2f4283f1cb45692420487c2a9608b52`. Les trois binaires correspondent au manifeste interne ; seul Linux x64 a été exécuté lors de cette vérification.
- Installation locale depuis l’archive, sans scripts ni accès réseau pour l’installation du paquet. Le SDK officiel `@modelcontextprotocol/sdk@1.32.2` a initialisé le serveur via stdio, listé `aevrix_run` et obtenu 42 avec un programme fictif. Ce test n’établit pas la découverte par un annuaire public.
- Le [manifeste](recovery/reconstruction-0.0.9/server.json) `io.github.mmxb88/aeverix` passe la validation JSON Schema 2025-12-11. Le 29 novembre 2026, npm renvoyait 404 pour `aeverix-mcp` et le MCP Registry ne listait pas ce nom exact. Ces noms ne sont pas réservés.
- **Non publié.** Le paquet est déclaré `UNLICENSED`, avec une note réservant l’artefact à l’évaluation. La licence de distribution, les notices applicables et les authentifications de publication doivent être confirmées. Aucun lien d’installation public tant que les registres n’ont pas confirmé la publication.

## 0.0.9 — publication preflight

Fresh offline validation: 46/46 MCP integration assertions, Go race/vet and 25/25 package/manifest audit checks passed. [Publication preflight report](recovery/reconstruction-0.0.9-publication-preflight.md) and [official SDK test candidate](recovery/reconstruction-0.0.9/sdk-smoke.mjs). Handoff kit provided separately. npm DNS and authentication, official SDK test, full Registry schema verification and explicit licensing decision remain blockers. No publication or deployment.

## 0.0.9 — état de la publication

Ce statut remplace les anciens points de blocage de prépublication ci-dessus. Le cœur MCP reconstruit est publié sous MIT sur [npm](https://www.npmjs.com/package/aeverix-mcp/v/0.0.9), avec les notices Go ; l’édition Professional reste privée. L’archive publique téléchargée a le SHA-256 `0d39cbdaf0170515616cc1cea91157df93340980198c56d0d762056cf61ff3b0`. Une installation sans authentification a ensuite réussi depuis un répertoire neuf avec `npm install aeverix-mcp@0.0.9`.

Sur Linux x64, le SDK MCP officiel 1.32.2 a initialisé le serveur 0.0.9, listé `aevrix_run` et exécuté un programme de test. Le manifeste `io.github.mmxb88/aeverix` a été accepté par le validateur officiel. L’entrée [MCP Registry officielle](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.mmxb88%2Faeverix/versions/0.0.9) est publique et active. Elle référence `aeverix-mcp@0.0.9` avec le transport stdio.

## Commercial recovery — static preview

The rebuilt English landing page in `website/` presents the MIT MCP core and the separate private Professional preview. Eleven local static checks passed; exact Git blob hashes matched the tested files. No checkout or private download. Render still points to the suspended repository; no deployment performed. See [commercial readiness](recovery/commercial-readiness.md).

## Professional — local beta acceptance

51 Python test methods passed, including actual recovered activation client, signed license, byte-exact private archive delivery and nine synthetic Advisor trials; refunded synthetic evidence blocks new delivery. [Validation report](recovery/professional-beta-local-validation.md). New loopback prototype, not direct Stripe acceptance or production backend. Private bundle delivered separately. No deployment or live Stripe action.

## Professional — read-only Stripe Sandbox adapter

57 local Python test methods passed. Strict single-item subscription/invoice/payment/charge linkage and refusal of partial refunds, missing evidence and mismatches tested with synthetic responses. Two existing sandbox payment chains independently checked via Stripe connector. Direct authenticated transport not executed. [Validation report](recovery/professional-stripe-adapter-validation.md). Private bundle supplied separately; no live action or deployment.

## Historical feature parity audit

The 0.0.9 reconstruction is operational but **not full historical feature parity**. Fresh Go race/vet and 57 Professional tests passed. Batch/FIFO resource scheduling, engine SDKs, dynamic WASM, expanded distribution and original performance remain missing or unverified. Complete source archive transfer remains outstanding. Both historical conversation share links could not be opened; recovered excerpts are not complete specifications. See [feature parity audit](recovery/historical-feature-parity-audit.md). No new publication, workflow or deployment.

## Reconstruction 0.0.10 — FIFO et batch (candidat privé)

Shared bounded Go scheduler, 1–4 workers, atomic batch admission, 32 outstanding jobs, FIFO dequeue and ordered results. MCP adds `aevrix_batch`. 384 FIFO outcomes, 512 differential comparisons, 20 repeated race runs, 25 isolation and 52 npm/MCP assertions passed. [Complete source tree](reconstruction/0.0.10/), [verified ZIP](archives/Aeverix-reconstruction-0.0.10-source.zip), [validation](recovery/reconstruction-0.0.10-validation.md). Static worker sizing only, not dynamic RAM/CPU control or a production multi-agent service. Public 0.0.9 unchanged. No workflow, deployment or publication.

## Reconstruction 0.0.11 — adaptive CPU/RAM dispatch ceiling (private)

Cgroup v2 sampling every 250 ms adjusts FIFO dispatch ceiling from 1 to 4 workers. Controlled 2→4→1 transition, 20 repeated race runs, full Go race/vet, 25 Linux isolation and 52 npm/MCP checks passed. [Full source](reconstruction/0.0.11/), [ZIP](archives/Aeverix-reconstruction-0.0.11-source.zip), [validation](recovery/reconstruction-0.0.11-validation.md). Heuristic planning only, not hard RAM/CPU limits or utilization feedback; unknown/non-Linux sample uses one worker. Public 0.0.9 unchanged. No workflow or deployment.

## Reconstruction 0.0.12 — SDK clients (private)

New stdin CLI and Python/Node subprocess SDKs validated locally; Rust draft not compiled (toolchain absent). Four Python test methods, 45 Node assertions, Go race/vet, 25 Linux and 52 npm/MCP checks passed. [Source tree](reconstruction/0.0.12/), [SDK guide](reconstruction/0.0.12/sdk/README.md), [ZIP](archives/Aeverix-reconstruction-0.0.12-source.zip), [validation](recovery/reconstruction-0.0.12-validation.md). Single-program wrappers, not original SDKs or batch APIs. Public 0.0.9 unchanged. No workflow or deployment.

## Reconstruction 0.0.13 — founding alpha compatibility (private)

Restored `assert` from the user-supplied founding example; exact original program outputs `64` then `approved`. 508 C99 comparisons, 126 strict sanitized builds, 46 WASI, 25 Linux and 61 offline npm/MCP checks, Go race/vet and Python/Node SDK tests passed. [Founding requirements and gaps](reconstruction/0.0.13/FOUNDING-REQUIREMENTS.md), [source](reconstruction/0.0.13/), [ZIP](archives/Aeverix-reconstruction-0.0.13-source.zip), [validation](recovery/reconstruction-0.0.13-validation.md). Static typing, explicit permissions and structured traces remain incomplete. Original alpha numbering is distinct from reconstructed releases. Public 0.0.9 unchanged. No workflow or deployment.

## Historical specification recovered through PR #39

User-supplied historical transcript clarifies the original language and security contracts, including expression-bodied functions, repeat, lazy choose, builtins, immutable integer lists, static checking without execution, permissions, JSON traces, cooperative cancellation, direct WASM/C99, SDK contracts, OCI and adaptive planner. [Detailed historical specification and restoration gates](recovery/historical-specification-pr01-pr39.md). Original validation figures are transcript-derived, not new results. Reconstruction 0.0.13 and public 0.0.9 unchanged. No new tests or workflows.

## Reconstruction 0.0.14 — static checking and historical expression functions (private)

`core.Check`, CLI `-check` (JSON without execution), opt-in `-strict`, and MCP `aevrix_check`; original `fn f(a:int):int = a+1;` syntax restored. 12 accepted / 36 rejected static cases, 300 differential budget checks, 23 CLI, 48 WASI, 516 C99 comparisons, 128 sanitized builds, 25 Linux isolation, 70 npm/MCP, Python/Node tests and Go race/vet passed. [Sources](reconstruction/0.0.14/), [ZIP](archives/Aeverix-reconstruction-0.0.14-source.zip), [validation](recovery/reconstruction-0.0.14-validation.md). Permission reporting is not enforcement; static checking remains opt-in for running existing code. Public 0.0.9 unchanged. No workflow or deployment.

## Reconstruction 0.0.15 — host-controlled permissions (private)

CLI/WASI/C99 generation and MCP run/batch now deny emit by default; explicit host grant required. 39 permission checks, 81 npm/MCP, 23 CLI, 25 isolation, 48 WASI, 516 C99 comparisons, 128 sanitized builds, 48 Node assertions, Python tests and Go race/vet passed. [Sources](reconstruction/0.0.15/), [ZIP](archives/Aeverix-reconstruction-0.0.15-source.zip), [validation](recovery/reconstruction-0.0.15-validation.md). Trusted low-level Go APIs still require explicit host authorization; C99 grant is at generation. Rust remains uncompiled. Public 0.0.9 unchanged; no workflow or deployment.

## Reconstruction 0.0.16 — historical builtins and selective choose (private)

Restores `min`, `max`, `abs`, `clamp`, `len` and lazy `choose`. 21 functional/error cases, 2688 budget comparisons, 604 C99 comparisons, 150 sanitized builds, 60 WASI, 87 npm/MCP, 39 permission, 23 CLI, 25 isolation, Python/Node SDK and Go race/vet passed. [Sources](reconstruction/0.0.16/), [ZIP](archives/Aeverix-reconstruction-0.0.16-source.zip), [validation](recovery/reconstruction-0.0.16-validation.md). Static check remains opt-in for execution; no new performance claim. Public 0.0.9 unchanged; no workflow or deployment.

## Reconstruction 0.0.17 — bounded historical repeat (private)

Nested `repeat` restored (integer count 0..10000, fresh scopes, per-iteration fuel, atomic errors). 22 scenarios, 2816 budget comparisons, 640 concurrent outcomes, 725 C99 comparisons, 180 sanitized builds, 80 WASI, 96 npm/MCP, 43 permissions, 23 CLI, 25 isolation, Python/Node SDK and Go race/vet passed. [Sources](reconstruction/0.0.17/), [ZIP](archives/Aeverix-reconstruction-0.0.17-source.zip), [validation](recovery/reconstruction-0.0.17-validation.md). Fuel accounting is reconstructed; no performance claim. Public 0.0.9 unchanged; no workflow or deployment.

## Reconstruction 0.0.18 — immutable typed integer lists (private)

Restores `ints`, `at`, `count`, immutable list parameters/returns and 256/4096 element quotas (32 KiB payload). 28 scenarios, 3584 budget comparisons, 160 concurrent outcomes, 821 C99 comparisons, 204 sanitized builds, 96 WASI, 105 npm/MCP, 43 permissions, 25 isolation, 23 CLI, Python/Node SDK and Go race/vet passed. [Sources](reconstruction/0.0.18/), [ZIP](archives/Aeverix-reconstruction-0.0.18-source.zip), [validation](recovery/reconstruction-0.0.18-validation.md). Structured original output remains pending; no new performance claim. Public 0.0.9 unchanged; no workflow or deployment.

## Reconstruction 0.0.19 — configurable resource budgets (private)

Restores `-fuel`, `-output-bytes` and `-list-elements` with per-run limits across native, WASI, C99 generation, MCP and Python/Node. CLI 256 KiB ceiling, MCP/SDK 64 KiB; zero output/list budgets permitted. 123 integration checks, 821 C99 comparisons, 204 regression sanitized builds, 96 WASI, 105 npm/MCP, 43 permissions, 25 isolation, 23 CLI, 71 Node and 5 Python methods; Go race/vet passed. [Sources](reconstruction/0.0.19/), [ZIP](archives/Aeverix-reconstruction-0.0.19-source.zip), [validation](recovery/reconstruction-0.0.19-validation.md). No hard RSS guarantee or performance claim. Public 0.0.9 unchanged; no workflow or deployment.

## Reconstruction 0.0.20 — cooperative cancellation and deadlines (private)

Context-aware reference/bytecode/cache/scheduler, CLI/WASI `-timeout-ms`, MCP `timeout_ms` (1..1000, shared batch deadline). Zero partial results on cancellation. 51 new integration checks, 20 race repetitions, 123 budget, 96 WASI, 821 C99 comparisons, 204 sanitized builds, 105 npm/MCP, 43 permissions, 25 isolation, 23 CLI, Python/Node SDK and full Go race/vet passed. [Sources](reconstruction/0.0.20/), [ZIP](archives/Aeverix-reconstruction-0.0.20-source.zip), [validation](recovery/reconstruction-0.0.20-validation.md). Cooperative, not hard wall-clock; C99 and SDK deadlines remain external, no concurrent MCP cancellation notifications. Public 0.0.9 unchanged; no workflow or deployment.

## Reconstruction 0.0.21 — deterministic logical traces (locally validated)

Native and WASI direct-engine JSON trace candidate with per-fuel-unit metadata, original source coordinates, no variable values in events, and atomic output. [Candidate sources](reconstruction/0.0.21/) and [validation status](recovery/reconstruction-0.0.21-validation.md). Local source recovery and exact Git tree comparison completed. Go race/vet, 60 source/fuel trace comparisons, 32 concurrent traces, 8 new native/WASI trace comparisons, 821 C99 comparisons, 204 strict sanitized builds, 96 existing WASI comparisons, 123 budget, 51 cancellation, 43 permission, 25 isolation, 23 CLI/analysis, 105 offline npm/MCP checks, 71 Node SDK assertions and 5 Python methods passed. Trace JSON preserves non-UTF8 output via optional Base64, and the trusted WASI runner has a 4 MiB trace-only response ceiling. Source ZIP and private npm candidate built locally; source tree is retained here. Exact fault positions and isolated/MCP/C99/SDK trace interfaces are pending. Public 0.0.9 unchanged. No workflow, deployment or payment.

## Reconstruction 0.0.22 — static diagnostics and verified corrections (locally validated)

New `core.Diagnose` and native `-diagnose` mode produce bounded JSON diagnostics and a verified single-semicolon insertion when the complete edited source passes static checking. No execution, automatic file modification or permission grant. Exact runtime locations and arbitrary repairs are not implemented. 20 CLI checks, 64 concurrent deterministic reports, Go race/vet and full local regression passed. [Source](reconstruction/0.0.22/) · [validation](recovery/reconstruction-0.0.22-validation.md). Source tree verified against local Git tree; archives supplied separately. MCP and public 0.0.9 contracts remain unchanged; no public publication, deployment or Stripe changes.

## Reconstruction 0.0.23 — typed execution results (locally validated)

New `core.RunStructuredContext` and native/WASI `-json` return ordered typed JSON values under `aevrix.result.v1`. Exact decimal int64, booleans, Unicode strings, lossless Base64 and immutable-list snapshots; existing permission and resource budgets preserved, no partial values on error. 140 source/fuel pairs, 64 concurrent executions, 27 new native/WASI/CLI assertions and local regression suites passed. [Source](reconstruction/0.0.23/) · [validation](recovery/reconstruction-0.0.23-validation.md). Direct engines only; MCP and SDK typed transport pending. Public 0.0.9 unchanged. No workflow, deployment or Stripe change.

## Reconstruction 0.0.24 — strict MCP and typed transport (locally validated)

Strict JSON-RPC framing, Unicode and duplicate-key rejection, exact envelope fields and identifiers, bounded nesting/tokens, validated session transitions and a 4 MiB response ceiling. Optional `aevrix_run` `format: "structured"` exposes direct-engine `aevrix.result.v1` through `structuredContent` and equivalent JSON text, with unchanged default text and host permissions. 32 new raw stdio assertions passed on native and offline npm, 105 legacy npm/MCP assertions, 123 budgets, 51 cancellation, 43 permission, 25 isolation and Go race/vet passed. [Source](reconstruction/0.0.24/) · [validation](recovery/reconstruction-0.0.24-validation.md). No official SDK certification, hard process-memory guarantee, remote transport or public publication. Public 0.0.9 unchanged. No workflow, deployment or Stripe change.

## Reconstruction 0.0.25 — native typed SDK adapters (Python and Node validated locally)

Python `run_structured` / `run_values` and Node `runStructured` / `runValues` decode tagged results into native exact integers (Python int / JavaScript BigInt), booleans, strings, bytes/Buffer and lists. Cooperative CLI deadlines are configurable separately from subprocess timeouts. Existing raw byte API and permission/resource constraints retained; typed mode direct engines only. 71 legacy and 51 new Node assertions, 9 Python test methods, 105 offline npm/MCP checks, 32 strict native MCP and 25 isolation checks plus Go race/vet passed. Rust raw JSON adapter remains uncompiled and experimental; not a typed Rust SDK. [Source](reconstruction/0.0.25/) · [validation](recovery/reconstruction-0.0.25-validation.md). Public 0.0.9 unchanged. No workflow, deployment or Stripe change.

## Reconstruction 0.0.26 — direct WebAssembly compiler (locally validated subset)

New `core.GenerateDirectWASM` and `aevrix-wasm` lower statically checked integer/boolean programs to standalone deterministic WebAssembly v1 binaries, with no interpreter or host imports. Native i64 arithmetic with overflow checks, conditions, repeat, lazy choose, logical fuel and output-byte bounds, fixed private memory, checked getters and atomic publication of results. ABI `run/count/steps/kind/value`. No functions, strings, lists or other builtins yet; the existing Go/WASI port remains distinct. 776 differential cases against both Go engines, 22 deterministic rebuilds, nine compile refusals, Go race/vet, 105 npm/MCP and 32 strict MCP assertions passed. Linux portable archive tested; sample module 877 bytes. [Source](reconstruction/0.0.26/) · [validation](recovery/reconstruction-0.0.26-validation.md). No wall-clock cancellation, browser/other-platform runtime or performance claim. Public 0.0.9 unchanged. No workflow, deployment or Stripe change.

## Reconstruction 0.0.27 — direct C99 compiler (locally validated subset)

New `core.GenerateDirectC99` and `aevrix-c99 -direct` lower statically checked int64/bool programs to standalone portable C99 statements, without bytecode arrays or an interpreter. Checked signed arithmetic, explicitly ordered operand evaluation, local bindings, if/else, bounded repeat, lazy choose and short-circuit logic, fuel and legacy output bounds fixed at generation. No partial language output on error; host I/O failure can still be partial. Existing default C99 generator remains available for the broader language. 161 direct cases, 1160 boundary/random expressions, 322 GCC/Clang UBSan builds, 644 exact comparisons, 27 deterministic rebuilds, 9 refusals; 821 legacy C99 comparisons, 776 direct WASM cases against both Go engines, Go race/vet, 105 npm/MCP and 32 strict MCP assertions passed. Linux portable archive tested. [Source](reconstruction/0.0.27/) · [validation](recovery/reconstruction-0.0.27-validation.md). Direct functions, strings, lists and typed ABI remain unsupported; no wall-clock cancellation, hard process sandbox or performance claim. Public 0.0.9 unchanged. No workflow, deployment or Stripe change.

## Reconstruction 0.0.28 — opt-in automatic engine planner (locally validated)

New `core.PlanEngine` and `core.RunAutoContext` choose the reference interpreter for small programs and bytecode for repeats, function declarations or at least 32 syntactic statements. Native CLI `-engine auto -plan` emits `aevrix.plan.v1` without running the program. Native/WASI auto supports text, typed JSON and traces; MCP auto supports text and structured results; Python/Node SDKs accept auto. Host permissions and limits checked every time, including cache hits, no fallback or repeated execution. Existing defaults and cgroup-aware batch worker scheduler unchanged. 420 differential comparisons, 64 concurrent cache tests, 54 new CLI/WASI/MCP assertions on native and npm, 105 legacy npm, 32 strict MCP, 123 budget, 51 cancellation, 43 permission, 25 isolation, 151 Node assertions, nine Python methods, Go race/vet passed. Linux portable archive tested. [Source](reconstruction/0.0.28/) · [validation](recovery/reconstruction-0.0.28-validation.md). Fixed heuristic, not performance-tuned; no speedup claim or automatic native compilation. Public 0.0.9 unchanged. Next: publication readiness review; no workflow, deployment or Stripe change.

## Reconstruction 0.0.29 — offline publication candidate (validated, not public)

The new MCP package preflight verifies exact eight-file allowlist, metadata/version/namespace consistency, absence of npm dependencies/lifecycle scripts, binary formats and SHA-256, and included Go notices. Candidate intentionally `private: true` and `UNLICENSED`; Professional and recovery assets excluded. 28 audit checks, nine negative archive cases, 105 legacy MCP/npm and 32 strict installed-launcher assertions, Go race/vet passed. No engine feature changes. [Source](reconstruction/0.0.29/) · [publication handoff](reconstruction/0.0.29/PUBLICATION.md) · [validation](recovery/reconstruction-0.0.29-validation.md). Prior 0.0.9 MIT publication documented above; current remote status not independently reverified in this session. Owner approval for new release licensing, official schema/SDK validation, npm and registry ownership/authentication, and external verification remain release gates. No publication, deployment or Stripe change.


## Commercial 0.0.30 — private sandbox operations

Recovered buildable Python beta and read-only Stripe adapter; durable SQLite invitation registry with hashed random tokens, expiry, rotation, revocation, unique identity and private file checks. Local admin and restricted-test-only server launcher. 71 Python tests passed (57 baseline + 14 new), including actual loopback activation/download with synthetic evidence, concurrent issuance and refund/revocation denial. Stripe connector independently confirms active USD 19/month sandbox pricing. [Private source](commercial/0.0.30/) · [operator guide](commercial/0.0.30/README-commercial.md) · [validation](recovery/commercial-0.0.30-validation.md). Original client archive unchanged. No public deployment, live charges, actual Checkout acceptance or direct authenticated runtime Stripe test. MCP 0.0.29 remains private; public core unchanged.


## Commercial 0.0.31 — verified sandbox Checkout onboarding

Adds operator-only `server.checkout`: strict completed paid sandbox Checkout and line-item verification, exact customer/subscription/price and current invoice matching, then fresh captured-payment evidence before durable invitation issuance. Concurrent/repeated issuance denied by registry; actual local activation and protected download exercised with synthetic Stripe responses. 80 Python tests passed, nine new. Independent Stripe connector reads confirm an existing completed USD 19/month sandbox Checkout and fully captured charge with no refund/dispute. [Source](commercial/0.0.31/) · [operator guide](commercial/0.0.31/README-checkout.md) · [validation](recovery/commercial-0.0.31-validation.md). No direct authenticated Python acceptance, new payment, actual customer delivery, public deployment or license change. No live billing. MCP core unchanged.


## Commercial 0.0.32 — HTTPS activation and download candidate

New optional `remote_client.py` with independently provisioned HTTPS origin and Ed25519 trust; TLS 1.2+, CA/hostname verification, no redirects/proxies, strict framing, bounded bodies, verified license and pinned archive SHA-256, private atomic output. 91 Python tests passed, 11 new, including real local TLS activation/download and refund/revocation refusal with synthetic Stripe evidence. Original client/backend and archive unchanged. [Source](commercial/0.0.32/) · [HTTPS and Render gates](commercial/0.0.32/README-https.md) · [validation](recovery/commercial-0.0.32-validation.md). Invitation remains a bearer credential, not independent customer account authentication. Test TLS wrapper loopback only; no public gateway, direct authenticated Stripe acceptance, external deployment or live billing. Render workspace confirmation required. Public MCP and licensing unchanged.


## Website 0.0.33 — public-only migration candidate

Updated static landing page in `website/`, with pinned public 0.0.9 installation instructions, Claude Desktop/VS Code examples, explicit private 0.0.29 distinction and sandbox-only Professional pricing. Exactly two publishable assets, no checkout or private download. 24 static and loopback HTTP checks passed; Chromium navigation was blocked by the test environment, so no browser-layout claim. [Deployment guide](recovery/website-0.0.33-deployment.md) · [Test evidence](recovery/website-smoke-results.txt). The existing Render static site was migrated in place to `mmxb88/Aeverix` and verified at [its unchanged public URL](https://aevrix-vq0b.onrender.com/). [Deployment](https://dashboard.render.com/static/srv-dc5afu7f3r2c73e4vi80/deploys/dep-dc5uoinf3r2c738bgqmg) was live at commit `b9dfbe07b3a53a11c2befa164d934935be0a0b44`. Independent HTTPS checks matched the exact approved bytes of `website/index.html` and `website/style.css`; `README.md`, `.git/config`, `commercial/`, `professional/` and `reconstruction/` returned 404. Automatic redeploys are off. No paid service or Checkout was enabled. Website bundle SHA-256 `60ec77e11e203632641fc20efbad5bbf15ae8a20ea9ce903c4984cf85add820e`.


## Commercial 0.0.34 — bounded WSGI gateway candidate

New opt-in `server.gateway.Gateway` applies strict application-level route, origin, HTTPS scheme and body restrictions, bounded rolling admission windows (60 global / 6 per authenticated subscription per minute by default), and a two-operation concurrent backend ceiling. Existing persistent SQLite invitations and Ed25519 verification reused. 103 Python tests passed, 12 new, including real local TLS WSGI activation/download, synthetic refund/revocation refusal, concurrency and rate limits. [Source](commercial/0.0.34/) · [Gateway guide](commercial/0.0.34/README-gateway.md) · [Validation](recovery/commercial-0.0.34-validation.md). Single-process candidate only; production ingress must enforce raw HTTP safety, durable private storage and external abuse controls. No actual authenticated Stripe runtime acceptance, public listener, deployment, costs or live billing. Public MCP and site unchanged.


## Commercial 0.0.35 — restricted sandbox acceptance runner

New `python -m server.acceptance` verifies existing paid sandbox Checkout and current entitlement, then performs original loopback activation, Ed25519 verification, pinned archive download and temporary invitation revocation. No Stripe writes or persistent customer registry changes. 109 Python tests passed, six new; complete synthetic path used 17 GET responses. [Source](commercial/0.0.35/) · [Operator guide](commercial/0.0.35/README-acceptance.md) · [Validation](recovery/commercial-0.0.35-validation.md). An independent execution of the exact runner passed its six stages using sanitized responses from the authenticated Stripe sandbox connector: existing USD 19 paid Checkout, entitlement, Ed25519 activation, archive SHA-256 and local revocation. This is a replay (`injected_test`), not direct Stripe HTTPS acceptance. Direct acceptance (`stripe_https_get`) remains unverified because the runner had no restricted sandbox credential and outbound Stripe DNS was unavailable. A local SQLite restore preserved revocation only when the backup included it; older snapshots require reconciliation before use. Report distinguishes synthetic and actual transport; no deployment, fees or live billing. Public MCP and website unchanged.


## Commercial 0.0.36 — observed Stripe evidence replay

Evidence-only milestone: unchanged runtime, sanitized field projection of actual sandbox connector observations, offline replay of the full temporary activation, signature verification, archive download and revocation path. 113 Python tests passed (four new), 17 injected GET calls in positive replay. [Source](commercial/0.0.36/) · [Guide](commercial/0.0.36/README-replay.md) · [Validation](recovery/commercial-0.0.36-validation.md). Stripe also confirmed a paid recurring invoice (`subscription_cycle`) in a separate AEVRIX sandbox test clock advanced from November 29 to December 30, 2026, with one fictional customer and the existing USD 19 monthly test price. The initial and renewal invoices belong to the same test subscription; the renewal PaymentIntent succeeded and the USD 19 charge was captured with no refund or dispute. The original Checkout subscription and live mode were untouched. An independent loopback test replayed the authenticated renewal field projection with identifiers remapped and the runner clock set inside the Stripe test period. The unchanged runtime verified the invoice, issued a signed licence, served the exact SHA-256-pinned ZIP, returned 401 after revocation, and preserved revocation after reopening SQLite. Stripe transport for that renewal check was injected from observed sandbox responses. Direct Python HTTPS for the separate initial Checkout has since passed as documented above; hosted delivery and renewal remain unverified. No live billing, deployment or expense. The [official Render site](https://aevrix-vq0b.onrender.com/) now pins the documented public MCP 0.0.29 via [PR #17](https://github.com/mmxb88/Aeverix/pull/17).

## Website public MCP 0.0.29 — deployment verified

[PR #17](https://github.com/mmxb88/Aeverix/pull/17) was merged at `1338f68b25c7b9f4c1119e702ed56f70826ede9a`. The exact revised HTML/CSS passed 26 local checks. The [Render deployment](https://dashboard.render.com/static/srv-dc5afu7f3r2c73e4vi80/deploys/dep-dc5v07u1egvs73ddc510) is live and publishes only the two approved files. Public HTTPS responses matched SHA-256 `4d1af7ade54467db3b12975985a86536ef50d02f3ea995175705fcf18f242a4c` (HTML) and `88442f86ab880eb54f536d7be05c58440e3afb68aa839ded96c3ab30e18616da` (CSS). README, Git config, and commercial, Professional and reconstruction directories all returned 404. Auto-deploy remains off. The site shows no live Checkout or Professional download. npm `next` is 0.0.29; `latest` remains 0.0.9. Anonymous exact-version installation, archive integrity and the three-tool Linux SDK smoke passed. Promotion is feasible using an authenticated maintainer's `npm dist-tag add aeverix-mcp@0.0.29 latest`, but has not been applied; older clients may rely on default output, which 0.0.29 intentionally denies unless the host grants `--allow-emit`. The public root and `/index.html` both return the same HTTPS canonical `Link` header pointing to `/`. This is a crawl signal, not an indexing claim.


## Commercial 0.0.37 — fail-closed recovery inventory

New operator-only `server.recovery` exports a bounded, transaction-consistent identity/revocation inventory without invitation tokens, digests or signing keys. Restoring to a separate denied registry permanently revokes all captured identities, preventing stale invitations from being reactivated via this procedure. 120 Python tests passed (seven new). [Source](commercial/0.0.37/) · [Recovery guide](commercial/0.0.37/README-recovery.md) · [Validation](recovery/commercial-0.0.37-validation.md). Availability is deliberately sacrificed for denial: independent reconciliation and credential recovery are required before reopening issuance. Private identifiers still require encrypted backup storage; no automatic customer recovery, real Stripe acceptance, hosting change or new expense. Existing runtime and public release unchanged.


## Commercial 0.0.38 — controlled Ed25519 signing-key preparation

New opt-in `server.key_rotation` prepares an exclusive private 32-byte Ed25519 seed and independently fingerprint-checked replacement trust files without changing customer/subscription/price or HTTPS origin. 127 Python tests passed (seven new), including real loopback server restart and renewed license with the original activation client, old-key rejection at the new server, synthetic refund and persistent revocation denial. [Source](commercial/0.0.38/) · [Rotation guide](commercial/0.0.38/README-key-rotation.md) · [Validation](recovery/commercial-0.0.38-validation.md). Existing runtime and v1 license contract unchanged. Manual coordinated restart and independent trust provisioning required; no automatic rotation, dual-key overlap, instant offline revocation, hosted acceptance or automatic subscription renewal. No site, live payment, cost or license change.

## Commercial 0.0.39 — locally tested private sandbox candidate

Adds domain-separated HMAC-SHA-256 audit records, atomic invitation mutations, audited WSGI authorization, independent checkpoint tools, recovery inventory and revocation capacity reserve. [Source and operator guide](commercial/0.0.39/README-audit.md). The recorded full local regression reports 160/160 passing tests (127 historical + 33 audit), with original pinned archive and local TLS, and synthetic/replayed Stripe evidence; [validation and manifest](recovery/commercial-0.0.39-full-regression.md). No functional file has changed during main integration. Previous development milestones remain in Git history and the recovery reports. **Private sandbox candidate only; not production-ready or a live-billing release.** [Operational release gates](recovery/commercial-0.0.39-release-gates.md). No changes to the public MCP, website or Stripe.


## Experimental multi-agent workflow planning

A separate [bounded workflow planner](experimental/workflow-planner/README.md) is under development: deterministic dependency waves and aggregate declared logical fuel validation, with six Go tests and 200 generated DAG cases passed locally with race instrumentation and go vet. This does not execute code or modify the released 0.0.29 core, Professional, Stripe or Render. Integration and measured performance remain future work.


## Execution layer and proposed core bridge

The experimental Execute API validates all programs and the graph before dispatch. Host policy (not agent input) controls worker count, declared aggregate logical fuel (at most 320,000; 10,000 per task), aggregate source bytes (256 KiB), per-program source (64 KiB), and aggregate output (64 KiB). An equal output allowance per wave is conservative; a task can be refused even when the total would fit with a different allocation. All later waves stop on failure or cancellation and partial results are withheld. Work already started is not rolled back. Dependency edges express ordering only, not automatic data transfer. Backend is trusted and must enforce the supplied limits. The proposed separate `corebridge` Go module connects to the repository's 0.0.29 core via Authorize, Check, DefaultLimits and Scheduler.RunBatchWithLimits. It is not part of the public MCP package. Two integration tests are authored but NOT executed: the complete core module is missing from the local checkout, and the actual `go test` attempt refused the missing replacement directory. On a complete checkout, run `cd experimental/workflow-planner/corebridge && GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off go test -race -count=1 ./...`. Local independent module: 12/12 test functions passed, including 6 new execution tests with a simulated trusted backend and 200 generated DAGs from the prior tests. Go 1.23.2 Linux amd64, `go test -race -count=1 -v ./...` 1.080s and `go vet ./...` succeeded. Log SHA-256 `dc3d82ab7ecad083d07c67fd097e81682a33c7240cd635efbe90b302cf4879ed`. No real-core performance, actual agent execution, MCP integration or release claim. No changes to billing or infrastructure.


## Verified core bridge and experimental local MCP workflow

Recovered the retained 0.0.29 source archive from the owner's Library (SHA-256 `9acf4321404aac7af344d0b5cba24b5d45b378f89a3599a07743740fe5c2a63f`); all 132 entries reconstruct the exact Git tree `0a17b78a2e593905df86aefde6aad7916f609a4f` at PR #25 parent `75f782e18c2af64859d621cf4e4ea0d67a5f7a2d` (including executable mode on npm/launcher.cjs). All eight existing experimental runtime/test/module blobs match GitHub. The earlier missing-source blocker is closed. On Linux amd64 Go 1.23.2 with GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off, `go test -race -count=1 -json ./...` in core produced 237 passing test/subtest events (74 top-level tests, four tested packages, three packages with no test files, zero failed or skipped test functions); go vet passed. Core regression JSONL SHA-256 `eed38f1d77de5d44209aefa34dba8b03f477c21171d7d71f7319c076628b8b33`. Independent planner 12/12, including 200 DAGs, rerun with race/vet; log `1e9bb96079dd23e3886d4b364a90703f677bb4de28a28590d292b0a21947c535`. Both actual core bridge tests pass; no longer simulated for these two tests.

Added a separate local stdio experimental MCP command `aevrix_workflow`, with the exact unchanged 0.0.29 strict JSON helper (blob `03fc08b91210d4c558b95804f29cec3ec39132b7`). Protocol 2025-11-25 and 2025-06-18 negotiation; initialize, initialized notification, ping, tools/list, tools/call. Request accepts only tasks with id, code, fuel and depends_on. Agent cannot grant emit, raise workers or set aggregate host budgets. Defaults: 1 worker, 10,000 declared logical fuel across the workflow, 64 KiB aggregate output, emit denied. Host may explicitly set --workers (1–4), --fuel (1–320000), --output-bytes and --allow-emit. Cooperative one-second execution context, not a hard CPU/RAM/wall-clock sandbox. Strict JSON rejects duplicate keys, invalid Unicode, unknown fields and null required values; failure returns generic tool error, no partial results. Dependency ordering only, not data passing. No remote listener, no credentials, no commercial entitlement check. Run from complete checkout: `cd experimental/workflow-planner/corebridge && go build -o aevrix-workflow-mcp ./cmd/aevrix-workflow-mcp`. Use absolute binary path in a local MCP client stdio config; for trusted demonstrations only, add `--allow-emit --workers 2` as host arguments. Tool arguments example: `{"tasks":[{"id":"x","code":"emit 6 * 7;","fuel":100,"depends_on":[]}]}`. The actual built subprocess returned 42 and four logical steps when explicitly granted; same input denied by default. Five new MCP test functions and both real-core bridge tests passed with race (7/7), go vet and build succeeded. Log SHA-256 `beeca149eabc3556b4052bbd4e20eb783f69653aaa3e7318395d6b1d82aeb83c`. Total 19 experimental top-level tests plus the 74 top-level core tests (237 including subtests). No official SDK integration or public MCP Registry publication, performance benchmark, licence integration, or new cost. Next: safe typed data binding, real multi-agent workflows and repeatable benchmarks before release.


## Experimental typed dataflow

New local tool `aevrix_dataflow` supplements the existing order-only workflow tool. Each task emits exactly one signed int64 or boolean, declares `output_type` (`int` or `bool`) and `bindings` (array of `{name,from}` referring to direct dependencies only). Names are restricted ASCII `input_` identifiers. Real structured bytecode results preserve exact signed integer values as decimal strings. Raw emitted text is never inserted as code: validated typed values are encoded into bounded canonical literal `let` prefixes, whose instructions count against task fuel. Placeholder static checks precede dispatch; actual sources are rechecked. Per-binding worst-case source reservation, host aggregate declared fuel, output limits, wave barriers and permission checks remain. Failure/cancellation withholds all results; already-started pure programs are not rolled back. Strings, lists, multiple emitted values, external I/O and agent API invocation are not supported in this mode. No hard OS isolation claim. Default emit denied; host explicit `--allow-emit` required. Example tool arguments: `{"tasks":[{"id":"a","code":"emit 6;","fuel":100,"depends_on":[],"output_type":"int","bindings":[]},{"id":"b","code":"emit input_a * 7;","fuel":100,"depends_on":["a"],"output_type":"int","bindings":[{"name":"input_a","from":"a"}]}]}`. Actual compiled stdio process yielded typed integer 42 with permission, and refused the identical call without it. Linux amd64 Go 1.23.2: 14/14 bridge and MCP test functions passed (7 newly added, 7 previous), 12/12 planner tests rerun with race detector (26/26 total), go vet and binary build succeeded. Bridge/MCP log SHA-256 `cec1eaec4602ae54608c13fa13b43e0cb52dd21afb81f06c018c3c585ef9e923`. Core sources unchanged; full core suite was not rerun in this step. No official SDK verification, performance benchmark, public publication or commercial deployment. Next: typed string/list bindings with a non-source data interface, and representative software workflow benchmarks. No fees or infrastructure changes.


## Experimental native typed workflow

Added isolated `experimental/workflow-planner/nativecore`, a snapshot of the exact 0.0.29 tree `0a17b78a2e593905df86aefde6aad7916f609a4f` with two new Go files and one modified checker; all other snapshot files remain identical (including historical packaging metadata and test logs, which are not new release evidence). The experimental bridge uses this local module; released reconstruction/0.0.29 and public MCP are unchanged. `CheckBound` verifies typed main-program inputs and host emit permissions; `RunBoundContext` injects native immutable values into a fresh VM environment rather than generating source. Exactly one matching payload per value, canonical signed int64 decimal strings, bool, UTF-8 strings, and integer lists up to 256 elements. Binary strings, arbitrary objects and nested lists are refused. 16 bindings and 64 KiB aggregate input payload/name accounting per task; one logical fuel unit per binding; imported list elements count toward cumulative list budget. Functions require explicit arguments. No partial output on error. Added `ExecuteTyped` and local MCP `aevrix_typedflow`, using the same bounded direct-dependency graph, host-only permission and output policy. Legacy `aevrix_dataflow` (scalar schema) and `aevrix_workflow` remain compatible. Typed values returned as core tagged unions (int decimal string, bool, string or ints array of decimal strings). Test subprocess retained 9007199254740993 exactly, computed 42 from a list, and passed `é; emit 999;` as text without executing it; default permission refused. Example task: `{"id":"a","code":"emit ints(6,7);","fuel":100,"depends_on":[],"output_type":"ints","bindings":[]}`; a dependent task can use `emit at(input_a,0)*at(input_a,1);` with direct binding `{ "name":"input_a", "from":"a" }`. Linux amd64 Go 1.23.2: `go test -race -count=1 -json ./...` in nativecore passed 242 test/subtest events (79 top-level; 5 newly added); `go vet ./...` passed; log SHA-256 `df2f9e12940e0b557af80ad8c5aa8b447393705b9f9efc0c67249f420ee4b149`. Experimental planner and bridge/MCP: 31/31 top-level tests with race (5 newly added; 26 prior rerun), go vet and build succeeded. Bridge/MCP log SHA-256 `a358c5f36e115c06dc9719fc8bb55b6156f31855da0d342100278ac5bb9e8e67`; planner log `3c0ecbf1fc55ced361f7c7e475255472b93f7e5356fc95145ea1142ff71f4c56`. No hard physical memory/CPU isolation, official SDK interoperability, token or latency savings, commercial entitlement or release claim. Next benchmark realistic workloads and add explicitly bounded records and host capabilities after security review. No Stripe or Render changes or added expense.


## Experimental named record workflows

Added `corebridge.ExecuteRecords`: each program declares 1–16 named fields in emit order, each using the existing int64, bool, UTF-8 string or integer-list tagged value. Explicit native field bindings address named fields of direct dependencies; schema/duplicate/name/reference checks and consumer type checking run before execution. Emitted count/types are checked at runtime. The same source, fuel, output, native input bytes/list limits, host emit permission and cancellation semantics apply. No nested records or new first-class language object syntax; this is a Go host-level structured workflow API, not yet exposed via MCP. The real invoice workflow emits quantity, price, note and integer list, calculates 42, preserves integer 9007199254740993 and injection-like text verbatim, and validates the total. New tests reject invalid schemas and bindings, incorrect output count/type, binary strings, runtime faults, consumer type errors, budget violations and cancellation without partial records. Linux amd64 Go 1.23.2, GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off: 24/24 bridge/MCP top-level tests (5 new) and 12/12 planner tests (36 total) with race detector; go vet and existing MCP build succeeded. Bridge/MCP log SHA-256 `a6334663bcfc55fa91033d40949a5bdef03c0002b9b77355f0e79be2e45043d5`, planner log `0df6b649704b9a111cf24bcc09d41155f2f50f9e282e2bd6600f3b94706819d5`. Neither core tree changed; native core suite not rerun in this step. No MCP record exposure, nested structures, official SDK interoperability, performance benchmark, commercial entitlement or public release yet. Next: expose named record workflow under strict MCP validation, then benchmark realistic pipelines. No new fees or Stripe/Render changes.


## Named record workflows through local MCP

The experimental stdio server now lists four tools, including `aevrix_recordflow`. Each task requires `id`, `code`, `fuel`, `depends_on`, `fields` (1–16 `{name,type}` objects in emit order), and `bindings` (0–16 `{name,from,field}` objects naming direct dependency fields). Types remain int, bool, UTF-8 string and ints; flat records only. The strict transport refuses unknown or duplicate keys, null required fields, unsupported types, fractional fuel and caller attempts to alter host permissions. The existing record engine checks field schemas, types, budgets, and cancellation and returns no partial records. Explicit host `--allow-emit` remains required. Example: task `invoice` with `emit 6; emit 7;`, fields `units:int, price:int`; dependent task `total` with `emit input_units * input_price;`, field `amount:int`, bindings `{name:input_units,from:invoice,field:units}` and `{name:input_price,from:invoice,field:price}`. Returned structuredContent includes records, waves and declared_fuel. An actual compiled stdio subprocess negotiated initialization, listed four tools, returned amount 42, exact int64 9007199254740993 and verbatim `é; emit 999;` with host permission, and withheld structured results without permission. Linux amd64 Go 1.23.2 offline: 28/28 bridge/MCP top-level tests (four new), 12/12 planner tests (40 total) with race detector; go vet and binary build passed. Logs SHA-256 `8bff4ef69a644aca2dbbc76009a967846efd98d8c29ac83a364a66d849e7320b` and `9a77054b893b6ce398f08f72e859a15fd56ad4db81261770eb1d54601b7b88b4`. Neither core tree changed; full nativecore suite not rerun in this step. No native record syntax or nested objects, official SDK verification, performance benchmark, public release, Stripe/Render change or expense.


## Experimental standard-library list reductions

Native language builtins `list_sum(xs)`, `list_min(xs)`, `list_max(xs)` accept `ints` and return checked signed int64. Sum of an empty list is zero; min/max of an empty list fail. Sum proceeds in list order and rejects intermediate overflow even if a later value would bring it into range. Every visited element consumes one additional logical fuel unit and is cancellable at that boundary in Go; trace events are `list_element`. Go reference, bytecode VM, bound inputs, and generated C99 VM support the same operations. Direct C99/WASM subset does not support them. The three new builtin names become reserved in the experimental core, so existing user declarations with these names require renaming. No public core 0.0.29 changes. Example `let xs=ints(6,7,29); emit list_sum(xs); emit list_min(xs); emit list_max(xs);` gives 42, 6, 29. Real compiled `aevrix_recordflow` subprocess produced the same named results from a native dependency list; default emit permission denied.

Validation Linux amd64 Go 1.23.2, offline: 254 passing core test/subtest events (82 top-level, 3 new top-level and 9 new subtests), 40/40 planner/bridge/MCP tests, race detector and go vet passed across all three modules. Core log SHA-256 `14050d5dec5a29b7880bf00bf853359ae33e04239128331f54458e27cf773c5d`, bridge `82051f2e70244090f6cb36f4addb1c21dff17df457936d469ce45dc7b71ad320`, planner `610a93dd755579450e688747686c9f112dcff4748ad7761cb7ebe19d5f940c11`. Reproducible targeted C99 check: in nativecore `go build -o /tmp/aevrix-native ./cmd/aevrix` and `go build -o /tmp/aevrix-c99 ./cmd/aevrix-c99`, then `python tests/reductions_smoke.py /tmp/aevrix-native /tmp/aevrix-c99`. Actual 140 exact stdout/stderr/exit comparisons across 10 source cases, 7 fuel budgets, GCC and Clang, 20 strict C99 UBSan builds; log SHA-256 `132c0e529fd5bd031e3472ca387773abeb5b39b3f7826b136068185a5a1bd5b4`. These are correctness tests, not measured performance gains. Nested native objects still pending; chose bounded standard-library operations first. No public release or infrastructure/billing change.


## Experimental standard-library list search

`list_index(xs, target)` returns the zero-based index of the first equal signed int64, or -1 if absent; `list_frequency(xs, target)` returns the total number of equal elements (zero for empty or absent). Both consume one extra logical fuel unit per visited element with Go cancellation/trace support. Index stops at the first match, frequency scans all elements. Reference interpreter, bytecode VM, native bound inputs and generated C99 VM agree; direct WASM/C99 subset remains unsupported. New builtin names are reserved only in the experimental core. Example: `let xs=ints(6,7,6,-3); emit list_index(xs,7); emit list_frequency(xs,6);` emits 1 and 2.

Validation: Linux amd64 Go 1.23.2 offline, 266 passing core test/subtest events (85 top-level, 3 new top-level and 9 new subtests); 28/28 bridge/MCP and 12/12 planner tests, race detector, go vet and build passed. Logs SHA-256 core `8151b753bf4260f645199c19762435252d745e2320646b668f192875fa587902`, bridge `62dd1f0f75079b4418d7d8e492c23e3faacc511bc2309d53f67e5985074cafc8`, planner `762ef7299f02a5b6e011001ca931d803a97685cf57ee769f661e3974f5c634c8`. `tests/search_smoke.py` and `tests/reductions_smoke.py` each passed 140 exact exit/stdout/stderr comparisons and 20 strict UBSan builds (GCC/Clang), using the newly built Go CLI and C99 generator as arguments. New search log SHA-256 `4bc626efe9f7d7c4e1a3e4b4f06bf665182797368f0890b15795defdb4c6d8d2`, reductions regression `132c0e529fd5bd031e3472ca387773abeb5b39b3f7826b136068185a5a1bd5b4`. Actual compiled MCP recordflow subprocess transferred a native list and returned index 1 and frequency 2 under host grant; default permissions denied without partial results. No nested objects, performance benchmark, public release, billing or infrastructure change.


## Experimental bounded Unicode text operations

`text_rune_count(s)` counts Unicode code points, not bytes or grapheme clusters; `text_rune_at(s,i)` returns the integer code point at zero-based index i. Both strictly validate the entire UTF-8 input, including the suffix after a requested index, and charge one additional logical fuel unit per decode attempt. Invalid UTF-8 and out-of-bounds indices fail; Go cancellation and trace (`text_rune`) apply at decode boundaries. `len(s)` still counts bytes. No normalization, locale collation or grapheme segmentation. Example `let s="é🙂a"; emit len(s); emit text_rune_count(s); emit text_rune_at(s,1);` returns 7, 3, 128578. Newly reserved names affect only experimental core. Reference, bytecode, native bound inputs and generated C99 VM supported; direct WASM/C99 subset pending.

Actual Linux amd64 Go 1.23.2 offline validation: 281 passing test/subtest events (88 top-level, 3 new top-level and 12 subtests); three CLI packages have no test files, no test functions skipped. Bridge/MCP 28/28 and planner 12/12. Race detector, go vet and builds succeeded. SHA-256 logs: core `0f2232e384a2d2f2470fac0efcfd71adcec393f56ef2859a513da34b606b16cd`, bridge `6d803353fdb577c4fee2a6cf2622ddcfa4abcfd0821b1424e2b2809d04cafcc8`, planner `4fe7e22d93c52f614db1311c16065c8a95d9752bfce8915e7f0bdd513fc3e52b`. `tests/text_smoke.py` passed 168 exact exit/stdout/stderr comparisons and 24 strict sanitized GCC/Clang builds; prior search and reductions suites reran with 140 comparisons and 20 builds each (448 comparisons, 64 builds total). Text log `bb2813326fc0b0ad16ef555f9ee065eb63160661f71607933f0196030b035d70`. Actual compiled MCP recordflow process transmitted native UTF-8 text and returned code point count 3 and point 128578 with explicit host permission; default denied, no partial results. No new performance measurement, nested objects, public release or changes to Stripe/Render.


## Measured workflow compilation optimization

`PrepareBound` retains the bytecode already generated by static checking, plus a private copy of the authorized input schema. Typed and record workflow preflight prepares each task once, retaining the immutable program for that workflow only; execution checks the exact input schema, value validity, fuel/list/output budgets and cancellation against a fresh VM. The legacy `RunBoundContext` also avoids its extra compilation. No cross-request cache, arbitrary bytecode loader or permission grant from agent input. Host must prepare again if policy changes. This trades retaining preflight bytecode until workflow completion for fewer repeated allocations; no hard RSS reduction is claimed. Three new core tests verify immutable schema, host authorization, nil/zero handles, invalid inputs, limits, cancellation and 64 concurrent executions with three fuel settings against the normal bound path.

See [benchmark evidence](experimental/workflow-planner/BENCHMARK-PREPARED.md) for methodology, raw samples and exact baseline. Medians of five alternating local trials per variant: records 124171 -> 72458 ns/op (-41.65%), 105176 -> 49134 B/op (-53.28%), 1021 -> 500 allocs/op (-51.03%); typed 92565 -> 64890 ns/op (-29.90%), 81465 -> 39326 B/op (-51.73%), 811 -> 400 allocs/op (-50.68%). End-to-end Go host workflows, not MCP transport, LLM tokens, CPU utilization, whole-process RAM, or cloud bills. Linux amd64 Go 1.23.2, AMD EPYC 9V74, GOMAXPROCS=2, cgroup quota 4 CPUs and memory.max 4 GiB; shared environment. 284 passing core test/subtest events (91 top-level, 3 new); bridge/MCP 28/28 and planner 12/12; race/vet/build succeeded. Log SHA-256 core `02f8bf83d886bba4b6c7016fa2bc0d26d7cc2aa17065f50c699f1f73a4e2322f`, bridge `88a43c8fc9743c13e29a93165222bd5adbc3d466887749d2464cf81b78194db7`, planner `a1f692b1bf1ba717a9dcd2c5fd49f4bde25e3decb50dfe192199215b3f98bfd8`. Real compiled MCP recordflow returned 42 from bound list; denied without explicit host grant. C99/WASM suites not rerun separately (no generated target changes). No public release, nested objects, Stripe/Render change or new expense.


## Experimental adaptive MCP workflow admission

Host opt-in `--adaptive-workers --workers 4` samples existing `core.SystemResources()` once before planning each valid tool call when the host ceiling exceeds one. All four workflow tools use the smaller of host ceiling and `core.AdaptiveWorkers` (visible cgroup v2 CPU quota, GOMAXPROCS, finite memory headroom). Unknown evidence falls back to one worker. The existing 32 MiB reserve plus 32 MiB per worker is a heuristic, not measured physical usage or reservation. Sampling is per request, not continuous within a workflow; fixed worker count remains default and the single-worker path skips sampling. The host's fuel, total output limits and permissions do not change; the existing division of output across waves can change per-task allowances when wave width changes. Agent arguments cannot override host policy. No host metrics exposed to callers. No new dependencies, OS sandbox or cross-platform resource detection; non-Linux or unsupported mounts conservatively use one worker. Actual Linux amd64 Go 1.23.2 offline tests: bridge/MCP 31 top-level tests and 4 subtests (35 pass events), planner 12 top-level (43 total top-level, 47 events); 3 new test functions and 4 subtests; race detector, go vet and build passed. SHA-256 bridge log `26d65402747a29854c6555597935073698363630b03438ab087c5b8e7ea9f64e`, planner `20f994a92db76f2faf586408f8fdfb664deae7e3a0658379b55e7135586d0d29`. Actual compiled stdio recordflow, three independent tasks, host ceiling four, visible Linux cgroup quota four CPUs and memory.max 4 GiB: with adaptive flag GOMAXPROCS=1 gave waves [[a],[b],[c]], GOMAXPROCS=2 gave [[a,b],[c]]; without flag at GOMAXPROCS=1 gave [[a,b,c]]. Every granted task returned 42; without host emit permission result denied. Lower memory headroom and unknown readings tested with injected samples, not by real pressure. Both core trees unchanged; full core/C99 suites not rerun this step. No measured RAM/CPU savings, cloud validation, public release, billing or infrastructure change. Next: measure sampler overhead and peak memory, then evaluate wave-level adaptation with stable per-task output budgets.


## Lower-allocation resource sampling and real MCP peak RSS

The experimental bounded system reader now uses a fixed local buffer while preserving fresh reads, the 8192-byte bound and worker policy. Five alternating trials show 10288 -> 4768 B/op (-53.65%) and 60 -> 46 allocs/op (-23.33%); median latency 40963 -> 41548 ns/op (no demonstrated speedup). Fifteen real MCP subprocess runs, 7500 recordflow requests and 60000 verified task results; adaptive stdout identical before/after. Median maximum process RSS 8888 -> 8816 KiB; fixed candidate 8848 KiB; overlapping ranges, no reliable physical RAM saving. See [raw samples and reproduction](experimental/workflow-planner/BENCHMARK-RESOURCES.md). 286 core test/subtest passes, 35 bridge/MCP and 12 planner; race/vet/build passed. Public core unchanged; no separate C99/WASM rerun, mid-workflow adaptation, cloud validation, commercial deployment or new expense.


Experimental workflow research: [host-only adaptive dispatch and evidence](experimental/workflow-planner/BENCHMARK-DISPATCH.md). Not a public or Professional release.

Experimental research: [live adaptive dispatch benchmark and validation limits](experimental/workflow-planner/BENCHMARK-DISPATCH-LIVE.md). Opt-in candidate, not a public or Professional release.

Experimental host-only bounded resource sample reuse: [benchmark and validation scope](experimental/workflow-planner/BENCHMARK-DISPATCH-INTERVAL.md). No public or Professional release.

Experimental nativecore cache locking: [contention benchmark and validation limits](experimental/workflow-planner/BENCHMARK-CACHE-CONTENTION.md). Not a public or Professional release.

Experimental typed-program cache: [local benchmark and validation limits](experimental/workflow-planner/BENCHMARK-BOUND-CACHE.md). Not a public or Professional release.

Experimental workflow cache integration: [typed/record benchmark and MCP smoke](experimental/workflow-planner/BENCHMARK-WORKFLOW-BOUND-CACHE.md). Host opt-in only; not a public or Professional release.

Experimental inline task execution: [benchmark and RSS measurement](experimental/workflow-planner/BENCHMARK-INLINE-WAVE.md). No public or Professional release.

Experimental cache retention controls: [capacity and physical memory measurements](experimental/workflow-planner/BENCHMARK-CACHE-CAPACITY.md). No public or Professional release.

Experimental host-only cache pressure policy: [validation and timing](experimental/workflow-planner/BENCHMARK-CACHE-PRESSURE.md). Not a public or Professional release.

Experimental shared resource observations: [local combined adaptive benchmark](experimental/workflow-planner/BENCHMARK-RESOURCE-WINDOW.md). Opt-in only, not a public or Professional release.


Experimental validation: see [the exact-commit local regression gate](experimental/workflow-planner/README.md#exact-commit-local-validation-gate). This is an opt-in development tool; it does not change public or Professional releases.

Experimental resource detection: [bounded Linux mount-table compatibility](experimental/workflow-planner/BENCHMARK-MOUNTINFO.md), local tests only.

Experimental resource compatibility: [alternate cgroup v2 mount discovery](experimental/workflow-planner/BENCHMARK-ALTERNATE-MOUNT.md).

Experimental resource sampling: [lower-allocation mount parser](experimental/workflow-planner/BENCHMARK-MOUNT-PARSER.md), local evidence only.

Experimental resource detection: [CPU metric and unified membership parsing](experimental/workflow-planner/BENCHMARK-MEMBERSHIP.md).

Experimental resource compatibility: [conservative cgroup v1 fallback](experimental/workflow-planner/CGROUP-V1.md), synthetic v1 evidence only.

Experimental resource evaluation: [paired process RSS/CPU benchmark](experimental/workflow-planner/BENCHMARK-PROCESS.md).

Experimental resource evaluation: [direct historical sampler comparison](experimental/workflow-planner/BENCHMARK-SAMPLER-HISTORY.md).

Experimental cache optimization: [ordinary cache metadata reuse](experimental/workflow-planner/BENCHMARK-CACHE-NODES.md).

Experimental typed cache optimization: [typed cache metadata reuse (synthetic evidence only)](experimental/workflow-planner/BENCHMARK-BOUND-CACHE-NODES.md).

Experimental typed cache optimization: [bounded schema keys (isolated warm-hit evidence)](experimental/workflow-planner/BENCHMARK-BOUND-SCHEMA.md).

Experimental native input optimization: [canonical integer decoding](experimental/workflow-planner/BENCHMARK-NATIVE-INT.md).

Experimental native input optimization: [prepared input decoding](experimental/workflow-planner/BENCHMARK-PREPARED-DECODE.md).

Experimental language research: [internal bounded native object foundation](experimental/workflow-planner/NATIVE-OBJECTS.md).
