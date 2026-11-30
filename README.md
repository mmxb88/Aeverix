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


## Professional 0.0.39 — isolated Live delivery review

The private [Checkout binding review](commercial/0.0.39/README-live-checkout-review.md) passed **336 local tests** with simulated provider responses. It is a development candidate, not an online gateway or an activation of sales. The PR #24 release proof below remains independent. See also the [Render ingress review](commercial/0.0.39/README-render-ingress-review.md) for verified staging constraints and launch gates.

The next isolated candidate ran **341/341 tests** on Linux with loopback-only networking. Five new TLS integration tests exercised the exact protected licence and archive-download routes, restart/idempotence, and denial after revocation, refund, wrong buyer or wrong mode. SHA-256 of the private execution log: `bcc8a41124962ddbf9208a62cba378721b1f78860fd114564c21082dafd3bddf`. Stripe and buyer identity were simulated; TLS, SQLite and Ed25519 were real. The private schema is v2 with no upgrade path from the experimental store. No hosted service, public endpoint, live payment or activation. Production still needs real identity and provider adapters, ingress validation, separate checkpoint and lifecycle renewal tests.

The isolated Stripe Checkout transport added 7 tests (**348/348 combined**; 27.769 s, Linux loopback only, cryptography 46.0.4). Mocked request and response fixtures verified strict credential modes, pinned pricing and local return paths, stable provider idempotency, and no active Live POST path. Sandbox Checkout creation is off by default. No request was sent to Stripe by these tests; Sandbox binder integration and true provider replies remain unverified. Private log SHA-256 `3688c0b212b16898889350458f37d4e6884d78f34d4ac1e9133339c349522ebd`.

The buyer-bound Sandbox candidate ran **355/355 local tests**, 26.692 s, isolated loopback and cryptography 46.0.4. It requires a trusted authenticated buyer and an exact Sandbox Checkout, matching signed receipt, current paid proof and an audited invitation. In the local state-reopen test it returned the same invitation without creating a second audit row. The actual custom AEVRIX product IDs work in the otherwise fixed policy, while session/URL and mode restrictions remain. New endpoint is unmounted, Stripe/identity test doubles only; no hosted or customer acceptance. Local log SHA-256 `f104ccb052b90b187d8cc9a5551ed9eba251a15132d98cb0ffb0d45381a58e59`. Runtime sources `f26b3cbdef77b26ee496b4e26a100b1ac473532d`.

The isolated buyer-to-archive Sandbox pilot passed **357/357 local tests** (29.512 s, Linux isolated to loopback, cryptography 46.0.4). Two independent TLS server processes reused the same private SQLite state and a separately held audit checkpoint. Same invitation after restart, no extra audit issuance, pinned archive downloaded after activation, and refusal after revocation. The buyer was an operator-provisioned test identity, and Stripe transport and signature fixture were simulated. The existing genuine Sandbox Checkout has no buyer-binding nonce; it cannot be used as automated ownership proof. This was not deployed or validated with a newly bound provider Checkout. Private log SHA-256 `701de5db073edf9d219db73f4d06b0a2855a85d9aa2fb3486aa080c4ee169be7`.

The private [Sandbox acceptance CLI](commercial/0.0.39/README-sandbox-acceptance-cli.md) passed **360/360 local tests** (27.949 s, loopback only, cryptography 46.0.4). It requires explicit test creation permission and a newly buyer-bound Stripe Checkout, rejects legacy rebinding and unpaid/unsigned/wrong-mode claims, and preserves one audited invitation across reopen. Provider responses were simulated; no real run, credentials, deployment or payments. The next genuine test requires a scoped test credential and an authorized receiver for the new, real signed `checkout.session.completed` delivery. Private log SHA-256 `a102a565e2567fade248ca76a68397834adf8f1b25b9eebad7af26835dc153f4`.

## Professional 0.0.39 — full local regression

An independent run of the unchanged verifier matched **85/85** frozen files and passed **321/321** tests on PR #24 commit `169838fd8a26a411f601f6b8031fe25bec6b8bb1`. See [release validation evidence](recovery/commercial-039-release-validation.md#independent-full-regression--2026-11-30-utc). Linux, loopback only, no provider credentials. This does not verify automatic Live delivery or authorize opening Checkout.

## Professional 0.0.36 — direct Stripe Sandbox acceptance

On November 29, 2026 at 17:58 UTC, the original `python -m server.acceptance` from commit `b99130f580b6e627fae0cd95b09c22a640a4ab51` exited `0` on Windows. The sanitized report returned `status: ok`, `mode: sandbox`, `transport: stripe_https_get`, and 17 read-only Stripe API calls. It verified the existing USD 19 Checkout, paid entitlement, activation, Ed25519 licence signature, archive integrity (SHA-256 `2c05a7bdd3a4a7e1605688a086105a2ade394c0cd22064033027611592ae8195`), and local revocation. The runner used a temporary registry and loopback delivery. This closes the direct authenticated transport gate for the initial payment only. Externally hosted delivery, webhook processing and hosted renewal remain unverified. No live payment or Stripe write.

## Professional 0.0.39 — direct renewal Sandbox pilot

On November 29, 2026, the operator ran the read-only renewal pilot on their PC under Debian WSL2 and confirmed the local output `status: ok`, `mode: sandbox`, `transport: stripe_https_get`, and TLS loopback ingress. The pilot checked a paid current-cycle Sandbox renewal and exercised signed license issuance, protected archive download and local revocation. The operator read the result aloud; the full JSON was not independently retrieved. No live payment, external deployment, or public ingress was enabled. This closes the direct transport check for the local renewal pilot only.

The next release gate is the [hosted Sandbox rehearsal](commercial/0.0.39/README-hosted.md): persist SQLite and the audit journal across restart, verify cold startup against an independently controlled checkpoint (including stale snapshot refusal), and recheck revoked access and protected artifact integrity on the hosted endpoint. Keep one gateway worker and keep all keys and artifacts private.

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

Commercial 0.0.39 hosted preflight candidate: explicit sandbox WSGI factory, strict private configuration, separate key material, required audit checkpoint, pinned archive and startup capacity check. 160 baseline tests rerun; 168/168 combined local tests passed (23.840s), including eight new hosted preflight tests. [Guide](commercial/0.0.39/README-hosted.md) · [Validation](recovery/commercial-0.0.39-hosted-preflight-validation.md). No live payments, external hosting or deployment; operational gates remain pending.

Commercial 0.0.39 hosted preflight storage rehearsal: 171/171 combined local tests passed (23.909s), including three new restart, rollback and real SQLite page-quota failure tests. [Validation](recovery/commercial-0.0.39-hosted-storage-validation.md). Runtime unchanged. Render free service cannot persist local SQLite; existing service left untouched. Hosted durable storage and independent checkpoint operation remain pending; no paid infrastructure, deployment or live payments.

Commercial 0.0.39 hosted preflight renewal rehearsal: 172/172 local tests passed (25.776s). Added real loopback HTTPS client/factory renewal lifecycle test with original archive, synthetic initial and renewed Stripe evidence, expired license/invitation, unpaid denial, paid renewal, partial refund and revocation. [Validation](recovery/commercial-0.0.39-hosted-renewal-validation.md). Runtime unchanged; no external Stripe or hosted renewal claim.

### Independent release validation

On 2026-11-29, the full commercial suite at `ff7257be64189a503bae7f4613abba0dbaf335ae` was rerun independently from verified Git blobs: **172 passed, 0 failures, 0 skipped** (20.282 s; Linux, Python 3.12.14, SQLite 3.53.1, cryptography 50.0.0; the project pins 46.0.4). Command: `python -m unittest discover -v` in `commercial/0.0.39`, with an empty environment except for basic process settings and no Stripe credentials. Test log SHA-256: `6b24aebaa51422e8f5259f32fb00bd2ec8b5751571fd252c82e9ced5b47d79ee`. The pinned Professional ZIP matched its documented SHA-256.

A separate four-process local rehearsal used synthetic credentials and Stripe responses: issued and revoked a licence, restarted the gateway application in a new process over the same SQLite file, confirmed the revoked invitation was denied without Stripe reads, and refused a stale database against the latest checkpoint. The checkpoint was a separate local directory in this test, not independently controlled storage. No host reboot, live Stripe or hosted renewal was tested.

The public static site redirected HTTP to HTTPS and served HSTS, `nosniff` and a restrictive meta CSP; it did not serve the licence endpoint. Do not enable commercial Checkout yet: an HTTPS sandbox gateway on persistent storage, an independently controlled current checkpoint, and a paid Stripe Sandbox renewal accepted over direct HTTPS remain release gates. The proposed Professional price remains USD 19/month; no live payment or deployment was enabled.


Commercial 0.0.39 — separate webhook intake candidate: strict signed Sandbox snapshot verification, private bounded SQLite receipt queue, event/object deduplication. Ten isolated local tests passed (0.069s); the prior 172 tests were not rerun in this step. [Guide and validation](commercial/0.0.39/README-webhooks.md). No endpoint, automatic fulfillment, live mode or deployment yet. Dot's hosted preflight branch is preserved.

Commercial 0.0.39 webhook fulfillment candidate: operator-approved private plan, existing strict Checkout verification, audited atomic invitation insertion and idempotent confirmation. 21/21 targeted tests (11 new, 10 receipt tests) passed locally in 0.300s; 12 parallel attempts created one invitation and one invite audit record. [Guide and validation](commercial/0.0.39/README-fulfillment.md). No public endpoint, automated ownership proof or delivery, renewal rotation, Stripe Live, deployment or payments. Expected combined suite 193; not rerun in this environment.

Commercial 0.0.39 webhook HTTPS boundary: isolated WSGI POST /v1/stripe/webhook, strict request framing and raw-byte authentication, bounded concurrency, empty acknowledgments after committed receipt and retryable storage errors. 32/32 targeted tests passed (0.923s), including 11 new HTTP tests and a verified loopback TLS round trip. Expected combined suite 204, not fully rerun. [Guide and validation](commercial/0.0.39/README-webhook-http.md). No public endpoint, live billing, Stripe configuration or deployment.

Commercial 0.0.39 Sandbox claim capability: operator-approved short-lived secret distinct from the payment and invitation, private exclusive grant, fresh payment verification on every retrieval and atomic idempotent issuance. 42/42 local targeted tests passed (1.083s), including 10 new delivery tests; expiry checked inside the issuance transaction. [Guide and validation](commercial/0.0.39/README-delivery.md). Expected full suite 214, not rerun. No public claim endpoint, autonomous identity verification, live billing or deployment.

Commercial 0.0.39 private claim HTTPS boundary: isolated POST /v1/claim, short-lived bearer capability in the Authorization header, strict no-body/no-query policy, no-store responses, bounded global admission and concurrency, fresh payment proof and audited idempotent invitation. 53/53 targeted local tests passed (1.926s), including 11 new claim HTTP tests and actual verified loopback TLS. [Guide and validation](commercial/0.0.39/README-claim-http.md). Expected full suite 225; 172 parent tests not rerun in this step. No public endpoint, autonomous ownership verification, live mode or deployment.

Commercial 0.0.39 unified Sandbox WSGI candidate: receipt, claim, license, download and liveness routes share one configured policy and audited registry; customer operations share the concurrency ceiling. 59/59 tests in the available local subset passed (1.895s), including six new integration tests; 24 existing source/fixture blobs matched Git. Synthetic archive in integration tests, production pin unchanged. Expected full suite 231; historical 172 not rerun. [Integration guide](commercial/0.0.39/README-commercial-app.md). No Render deployment, public customer access or Live payment activation.

Commercial 0.0.39 operator-approved customer CLI: private claim retrieval, saved invitation activation and protected download, with verified TLS, bounded response checks and atomic private outputs. 65/65 available local tests passed (2.431s), including six new customer tests and actual composed loopback TLS lifecycle with synthetic archive; original pin unchanged. Expected full suite 237, historical 172 not rerun. [Customer workflow](commercial/0.0.39/README-customer-client.md). No public signup, deployment or live payments.

Commercial 0.0.39 operator-assisted onboarding: durable private approval bundle, exclusive grant/customer file publication, exact retry after interrupted handoff, fixed trust and expiry. 71/71 available local tests passed (2.782s), including six new onboarding tests; 28 unchanged source and fixture hashes matched the parent. Expected full suite 243, historical 172 not rerun. [Onboarding guide](commercial/0.0.39/README-onboard.md). No public signup, identity automation, Render changes or live payments.

Commercial 0.0.39 release validation freeze: 64-file Git manifest for source 902b082d8e64862f754639c1d6aea9a46ca3ae02, reproducible clean-copy test checker and explicit activation gates. Local 71/71 rerun passed (2.557s); 30 exact files verified, 34 absent, full 243-test check correctly refused the incomplete local checkout. Checker harness verified the staged subset, file mismatch, count and log overwrite refusals. [Release validation and activation guide](recovery/commercial-039-release-validation.md). No runtime change, hosted deployment, payment activation or extra expense.

Commercial 0.0.39 — operator-assisted renewal: signed invoice receipt, fresh current paid Stripe proof, exclusive retry plan, audited compare-and-swap rotation capped at paid period end or 30 days. Nine new tests and 80/80 available local tests passed (2.780s), expected full suite 252 not rerun. [Renewal guide](commercial/0.0.39/README-renewal.md). No scheduler, automatic credential delivery, Live billing or deployment.

Current release freeze supersedes 243-test target: source 065d9058fb9ac4e1f44b23828b20a2b23143d7d1, 66 files, 252 expected tests. Local preflight matched 32, 34 missing, refused as required. 80 available tests passed. Full validation remains pending.

Commercial 0.0.39 — offline Live entitlement preparation: shared strict evaluator with fixed Sandbox public entry point and separate Live snapshot diagnostic. 8 new tests, 88/88 available tests passed (2.824s); mixed-mode data refused, Sandbox live-key and license guards unchanged. [Live review scope](commercial/0.0.39/README-live-review.md). Expected full suite 260; historical 172 not rerun. No live network transport, issuance, payment or deployment.

Latest release freeze: source 0f781e493eadcfdf3db306595640e24a50879bfc, 68 files and 260 expected tests. 88/88 available local tests passed. Local preflight correctly refused 34 missing historical files; 34 matched, none changed. Full regression pending; no live activation.


Commercial 0.0.39 — isolated restricted Live GET diagnostic: no write routes, no automatic mode switching, no licence issuance. Nine new mocked transport/binding tests passed; expected total 269, full regression pending. [Scope and limitations](commercial/0.0.39/README-live-review.md). Existing Sandbox runtime and Render services remain untouched; USD 19/month remains the proposed price.

Latest release freeze: source 4d1bff6725b403363281b0d071ddfa28c001b1be, 70 files, 269 expected tests. The 68 previous runtime blobs are unchanged and both new blobs match the isolated test run. Full regression remains pending; no deployment or Live activation.


## Live merchant catalog checkpoint — Taskora

The owner explicitly approved Taskora as the Live merchant while retaining AEVRIX Test as a separate Sandbox. Authenticated Stripe Live readback confirmed card payments and payouts enabled, the existing USD 19 monthly recurring licensed price active, and that price attached as the default to the existing Aevrix Professional product. The product remains inactive and unavailable for purchase. Before the catalog update, zero subscriptions were found for the price and none of the three active account payment links referenced it. No payment link, Checkout session, subscription or charge was created. No tax settings were changed; tax behavior remains unspecified by owner request, not a determination of tax obligations. No Render change or additional service purchased. Before enabling customer purchases, validate full regression, separate Live issuance and fulfillment, merchant disclosure, tax treatment, and launch approval. Do not modify other Taskora products or reuse Sandbox keys/state. The 70-file/269-test runtime freeze is unchanged; this is documentation of provider-side catalog changes only.


## Operator-only Live licence candidate

Added `server.live_license` with an independent Ed25519 signature domain and Live-only verifier. The issuer requires a restricted Live Stripe credential and rejects a signing key matching the independently supplied Sandbox public key. The operator must verify that the supplied public key actually belongs to the Sandbox and independently authenticate the customer; the primitives do not provide ownership, durable issuance, revocation state, delivery or customer authorization. Each issuance requests fresh Stripe evidence through the existing five-route HTTPS policy, checks the paid period, refund/dispute status, identities, mode and evidence freshness, and caps token lifetime at 24 hours or the end of the paid period. Offline verification cannot detect refunds until expiry. Existing Sandbox code is unchanged. The narrow untaxed USD 19 policy still refuses taxed invoices; no tax decision or production activation. The original Professional archive and its client do not yet consume Live licences. No public route or actual Stripe call was made.

Local validation: 18/18 tests passed (0.095s), including 9 new licence tests and 9 existing transport tests. Mocked HTTP responses passed through the actual strict evaluator; Ed25519 operations were real, using disposable keys. Five existing dependency/test blobs matched the prior Git tree. Expected combined suite 278, not fully executed. No Render or Stripe changes. Tested new blobs: `c871b10d29f4c582f949bb057af3899126e4a153` and `65271017db316c127118bc866f54e82d6a77b6a5`.

Latest release freeze: source e43a18d0480580447294ed29deca032068bc31fd, 72 files, 278 expected tests. All 70 prior runtime blobs unchanged. 18/18 targeted tests passed, full regression pending; no deployment or Live customer activation.


## Live webhook receipt staging on shared Taskora merchant

Added `server.live_webhooks.LiveInbox`: raw signed snapshot authentication, 300-second signature tolerance, strict true Live flags on both event and relevant object, direct-account context only, separate SQLite application/schema identity and price binding, distinct endpoint secret checked against independently provisioned Sandbox secret digest. Only `checkout.session.completed` and `invoice.paid` are staged; Checkout creation must set server-owned `metadata` and `subscription_data.metadata` (`project=aevrix`, `price_id=<configured price>`). Invoice routing uses the subscription metadata snapshot. Routing metadata is not authoritative product/payment/ownership evidence; every delivery must independently verify the current Stripe entitlement. Unmarked or differently marked events are ignored. No secrets, raw payloads or personal customer fields are stored in receipts. No HTTP route, customer delivery, reconciliation of missing metadata or automatic revocation is implemented here. Separate durable state, refund/dispute reconciliation, restricted ingress and verified Live provider events remain release gates. Reference: https://docs.stripe.com/billing/invoices/subscription and https://docs.stripe.com/webhooks.

Validation: 28/28 local targeted tests passed in 0.185s (10 new webhook tests, 18 existing Live tests), no ResourceWarning. Synthetic HMAC and SQLite tests included wrong mode, wrong product routing, stale signatures, schema mismatch, restart/reopen, capacity, and 12 concurrent copies producing one receipt. HTTP Stripe responses in existing tests were mocked. Log SHA-256 `33f4d2880c229fbb1b9983a502b23f48b35bce0eb95519d6786f4d5988ae1dc9`. Tested new blobs `3e4d22c66629a9ed051f905fee52e0efa31a79ef` and `ee57cd11936ed9741bb16a3c2eb24c0f0d84710e`. No Stripe network request, Render change or payment. Expected full suite 288; complete regression not run.

Latest release freeze: source 76010c6e12dbf60e7d51d3bf6458a741702868c2, 74 files, 288 expected tests. All 72 prior runtime blobs unchanged. 28/28 targeted Live tests passed; full regression pending. No deployment or Live customer activation.


## Live webhook HTTP boundary

Added `server.live_webhook_http.LiveWebhookEndpoint` for `POST /v1/stripe/live/webhook`. It accepts only a LiveInbox, exact expected host and trusted WSGI HTTPS scheme, rejects ambiguous request framing, bounds request size and concurrent work, verifies original signed body through LiveInbox, acknowledges committed, duplicate or ignored events with HTTP 204 and returns retryable 503 for unavailable storage or capacity. This is a WSGI component only: no listener, public endpoint, provider webhook registration, fulfilment or payment. Deployment requires a trusted TLS ingress that rejects duplicate/framing headers and supplies the actual scheme; do not trust client-forwarded headers. Routing hints are not payment or identity proof. Configure distinct Live/Sandbox secrets and state. No changes to existing Sandbox or Taskora services.

Local targeted run: 35/35 passed in 0.205s (7 new WSGI tests and 28 existing Live tests), no ResourceWarning in captured output. Synthetic signed events and real temporary SQLite databases; mocked Stripe transport, no external network or TLS handshake. Tests cover duplicate after reopening inbox, unrelated products, invalid signatures/mode, scheme/host/path/method, framing, limits and retry. Log SHA-256 `a4ca180625efcff6af3ec9d6ddb00dd49e1d78cbf800551a5d324174e3334afe`. New tested blobs `514352f173965f0d14481aadc1586cc797251c01` and `be8e1a229d4a905d24eac97f6b9cdc1aec5964e2`. Expected total 295, full regression pending.


Latest freeze: source 29d602428c3484e8f00e2a4bf862461f8d590fcc, 76 runtime files, 295 expected tests. All 74 preceding runtime blobs unchanged. 35/35 targeted Live tests passed (0.205s; seven new WSGI tests), eleven local blobs verified against Git. Full regression and deployed HTTPS ingress acceptance remain pending; no Stripe or Render changes, no payment or additional cost.


## Operator-approved invoice receipt to Live licence

`server.live_fulfillment.issue_from_receipt` requires an independently authenticated buyer (trusted operator assertion, not automated ownership proof), matching Live inbox/issuer price, and a stored signed `invoice.paid` receipt. The current invoice ID is compared inside the same fresh strict Stripe evidence check that precedes Ed25519 signing. A Checkout-only receipt, obsolete invoice, mismatched customer/subscription, wrong price, failed lookup, refund or unpaid invoice cannot authorize a bundle. The method returns an in-memory licence and trust configuration for private operator handoff; no customer-facing route, durable issuance journal, automatic delivery, exactly-once issuance or actual payment. Each retry rechecks evidence and may generate a new licence; existing standalone trusted operator issuer remains available. Do not expose the ownership flag to an untrusted caller. Existing Sandbox unchanged; Live policy still rejects taxed invoices and original Professional archive remains Sandbox-only.

Actual targeted execution: 43/43 tests in 0.288s, including 8 new invoice fulfilment tests and 35 previous Live tests, with `-B -W error::ResourceWarning`. Synthetic signed events, private SQLite, real Ed25519 and mocked Stripe HTTP. Reopened inbox and subsequent invoice tested. Log SHA-256 `6d38a456f1627411067db426bb3cb2df2b9d51dc29f6983de5a0772f2602e742`. Changed issuer blob `8bfa8d44518b0256841806d95d512597aae71141`, new module `b5ffe9a2ec75bc8f7c142dbdbee0a4ab0da5797a`, new tests `dcb54938de7f0f03c1fd949eb62341e9caf36ed5`. Expected combined total 303; no full regression, network calls, Render changes, tax changes or new fees.


Latest freeze: source 493ea95c5d7993d0562a2fc6303f36135ff0282f, 78 runtime files, 303 expected tests. 75 preceding runtime blobs unchanged, one issuer deliberately changed, two files added. 43/43 targeted Live tests passed (0.288s; eight new invoice fulfilment tests), three modified/new blobs verified against Git. Full regression and deployed acceptance remain pending; no actual Stripe or Render changes, no payment or additional cost.


## Explicit Professional Live client entry point

The offline Live verifier is now in `live_license_guard.py`, shared by the operator issuer and the separate `live_advisor.py` entry point. The existing `advisor.py` command remains Sandbox-only. The Live entry point rejects Sandbox trust/tokens and never falls back to Sandbox. A private candidate client can run without server modules using only advisor.py, live_advisor.py, license_guard.py, live_license_guard.py and the pinned cryptography dependency. Run `python live_advisor.py input.json --workload arithmetic --agents 32 --license-file /private/live.lic --trust-config /private/live-trust.json`. Provision trust independently via an authenticated channel, not from an untrusted licence bundle. Offline enforcement is cooperative, not tamper-resistant DRM; a refund cannot invalidate an offline token before expiry. The original pinned archive is unchanged and is not a Live distribution package. Secure handoff, release packaging, full regression, deployed acceptance and tax review remain gates.

Local actual execution: 49/49 targeted tests passed in 9.483s (six new client tests, 43 existing Live tests) with ResourceWarning treated as error. Separate client-only directories and real subprocesses verified actual analysis, cross-mode denial, wrong domain/identity, expired licence before reading input, missing/duplicate/oversized files. Real Ed25519 with disposable keys and mocked Stripe HTTP. Log SHA-256 `7631006ce0d28580c77fa5956eb954fe9890a3a66a43eeb6fad2b0320f490843`. Expected full total 309; no full regression or release packaging, no Stripe/Render changes, no payments or additional costs.


Latest freeze: source 2e61ad2aeed2f79c46fe66c6f31bf03d2f1bb0d4, 81 runtime files, 309 expected tests. 76 preceding runtime blobs unchanged, two intentionally refactored, three added. Actual local targeted execution: 49/49 passed (9.483s), six new client-only tests and 43 existing Live tests. Five changed/new runtime hashes match tested bytes. The original pinned Sandbox archive remains unchanged; Live distribution package and full regression remain pending. No Stripe or Render changes, payments or additional cost.


## Private Live Advisor distribution candidate

`python -B build_live_package.py --output /private/aevrix-professional-live-0.0.39-candidate.zip` builds a deterministic ZIP from five hash-pinned client files, generated instructions and SHA-256 manifest. Only the Advisor subset is packaged; no server, customer data, licence, trust configuration, or credentials. Output is exclusive/non-overwriting and restricted on POSIX. The package is not signed or published; authenticate its SHA-256 independently before handoff. No automatic delivery or renewal; dependency installation is separate. Candidate locally built: 17,941 bytes, SHA-256 `9cbc59d20c6fc1d12de343aac6c689738b75c67e836f1a8bd1ac274ce3568b88`. The original Sandbox ZIP is unchanged. Actual test execution: 54/54 targeted tests passed in 12.946s (five new package tests, 49 existing Live tests), using cryptography 46.0.4, with ResourceWarning promoted to error. Extraction, real local CLI analysis, cross-mode denial, manifest integrity, reproducibility, tampering and private output checks passed. Log SHA-256 `00c891bfeda54450429f709c26b0d783a1be1c54ee8120394310eaf563d69a04`. No external Stripe calls, no charges or deployment. Expected full total 314; full regression and hosted acceptance still pending. Secure customer handoff, tax review and activation remain gates.


Latest freeze: source cb730db9d8bde5f4f565be0b5d2f7c55759f3db1, 83 runtime files, 314 expected tests. All 81 preceding runtime blobs unchanged, two added. Actual local targeted execution: 54/54 passed (12.946s), five new package tests and 49 existing Live tests. Both new runtime hashes match tested bytes. Private candidate archive built locally, 17,941 bytes, SHA-256 9cbc59d20c6fc1d12de343aac6c689738b75c67e836f1a8bd1ac274ce3568b88. Original pinned Sandbox archive unchanged. Full regression and hosted acceptance remain pending. No Stripe or Render changes, payments or additional cost.


## Private operator handoff candidate

`python -m server.live_handoff` prepares one private, exclusive JSON handoff containing the Live licence, trust configuration and pinned Advisor candidate archive digest. Requires independently confirmed buyer identity, matching signed invoice receipt, fresh Stripe paid evidence, a distinct Live signing seed, and private POSIX directories under operator custody. Secrets are supplied privately via `AEVRIX_STRIPE_LIVE_KEY`, `AEVRIX_STRIPE_LIVE_WEBHOOK_SECRET` and `AEVRIX_SANDBOX_WEBHOOK_SHA256`; never commit credentials. Run with `--inbox`, `--signing-seed`, `--sandbox-public-key`, `--price`, `--product`, `--stripe-version`, `--invoice`, `--customer`, `--subscription`, `--output` and `--ownership-confirmed` only after authenticating the buyer. Output uses a private temporary file, fsync and exclusive hard link. If an error happens after linking, inspect the private output before retrying. Operator must separately authenticate the trust key and archive digest for the recipient, transfer the package/licence via a secure authenticated channel and supply licence/trust as the separate client files. No actual transfer, automatic renewal, exactly-once issuance or customer endpoint. The candidate archive remains private, unsigned and unchanged. Actual local targeted test run: 61/61 passed in 11.906s (7 new handoff tests, 54 rerun), `python -B -W error::ResourceWarning -m unittest discover -s . -p 'test_live*.py' -v`. Log SHA-256 `61a132a1dba5a3b72e8cf9336c60d201205cf0ce16623ab835ce0455801a2882`. Tested payment and identity refusal, candidate tamper refusal, private permissions, exclusive output, retry and cleanup, and valid cryptographic bundle. Mocked Stripe HTTPS, no actual payments. Full regression still pending: GitHub returned the original ZIP in base64, but no complete private checkout is mounted in the local environment. Expected total 321. No Stripe/Render changes or added expense.


Latest freeze: source 3c3c4697b4944532789ba52b20d4e1d26e55f14f, 85 runtime files, 321 expected tests. All 83 preceding runtime blobs unchanged, two added. Actual targeted local run: 61/61 passed (11.906s), seven new private operator handoff tests and 54 existing Live tests. Both new runtime hashes match tested bytes. Full regression remains pending; no complete private checkout mounted. Private handoff is saved locally, not delivered. No Stripe or Render changes, actual payment or additional cost.


## Expanded regression checkpoint — Live and Sandbox client

At commit `07b2038499a6c483c2a26e6ab8b78645d44899c5`, the local subset was expanded by three exact historical files (`test_advisor.py`, `test_license_guard.py`, `example.synthetic.json`). All 25 available runtime/fixture blobs independently match the 85-file release manifest. Executed `python -B -W error::ResourceWarning -m unittest discover -v` with a minimal environment: 96/96 passed in 16.392s (61 prior Live tests rerun, 35 historical Advisor/Sandbox licence tests). Log SHA-256 `f3ba4b0f91290f34ebfef0507055808a6f8f0d394e9691933b633249d56cc138`. Cryptography 46.0.4. The 60 remaining manifest files were not locally mounted; 225 expected tests have not been executed in this run. Full 321-test acceptance remains pending. GitHub connector returned the original archive in base64 but no complete checkout was transferred; no PR workflow run reported and runner status could not be verified. No runtime changes, no deployment, no Stripe modifications or payment. Preserve the frozen manifest/source and keep purchases disabled pending acceptance.

### Sandbox private receipt relay

[Private push-only handoff](commercial/0.0.39/README-sandbox-receipt-handoff.md) accepts the original signed receipt of the one bound Sandbox Checkout and acknowledges only after durable commit or an already recorded duplicate. There is no read route or Live mode. Tested at `87e4e130c6058e9a34b186fad6c82b469d8aad61`: **363/363** tests in 30.650 s, no skips, isolated loopback only, cryptography 46.0.4. Three new real loopback-TLS tests cover byte-preserving signature verification, expiry, wrong scope, durable deduplication and failure before commit. Combined test log SHA-256: `ab1876e41a3c57ed5d030b66a3b70e05fa1c8b7d0c8ed4a8c7daf9003c8e8857`. This is not a hosted capture: the existing public preflight receiver cannot supply original receipts. No Checkout, Stripe calls, hosted deployment, or Live change was performed for this validation.

### Sandbox signed ingress to private durable Inbox

[Two-hop capture](commercial/0.0.39/README-sandbox-capture.md) verifies the precise bound Sandbox Checkout before forwarding unmodified signed bytes through verified TLS without saving the raw payload. The public capture acknowledges only after private durable storage confirms commit or deduplication. Tested at `ea1afd39b63f65c9fdb2072ddeeec83a913d5b70`: **365/365** tests in 33.338 s, no skips, isolated loopback, cryptography 46.0.4. Two actual TLS loopback tests covered storage failure, retry, byte equality and rejection before private egress. Combined log SHA-256: `dbfe84ec005f243cb21c25e5cd6141b5619c2094ae239ae343706f4d5a942d4e`. Both signatures used test fixtures; no deployment or new Stripe Checkout ran, and Live was not used. Next: enforce trusted HTTP framing on Render and verify the free public sender to the existing paid private Sandbox listener with the persistent Inbox, before scheduling a new Stripe Sandbox Checkout.

### Hosted Sandbox network preflight

On 2026-11-30 at 02:37:44 UTC, the existing public free Render service in Oregon queried the existing private Sandbox service's fixed internal address. The private health endpoint responded with HTTP 204. Render app log: `AEVRIX_SANDBOX_NETWORK {"status":"ok","scope":"sandbox-network-preflight","private_health_204":true,"webhook_armed":false,"stripe_calls":0}` at [deployment](https://dashboard.render.com/web/srv-dc6deal6e07s73dk4lhg/deploys/dep-dc6e2kh7lnhs73es2p4g). Exact [probe source](https://github.com/mmxb88/Aeverix/blob/05076a1ac35ca3b877e5911fdfc0f382d310d627/ops/render-sandbox-ingress/network_preflight.py), SHA-256 `4fd9ab52a35a36db84551ff5916e5f75e6e4b0482d8a8bb0ab44d61c6eebd765`. This proves only hosted network reachability over an internal, non-secret HTTP health check; private TLS, persistent receipt intake, and a new Stripe Sandbox Checkout have not yet been run together on Render. No Stripe destination, provider credential, or Live flow was active.

### Sandbox listener transport hardening

[Defensive HTTP/TLS listener](commercial/0.0.39/README-sandbox-strict-listener.md) checks the fixed request target, headers and length before passing the body to the application. It enforces transport deadlines, requires a pinned direct TLS identity or authenticated loopback proxy boundary, and returns a bodyless HTTP 204 with no Content-Length only after the application acknowledges. Tested at `d6454e53d3f365a0e4a5de9dd9478c12b2fbcc81`: **368/368** in 30.945 s with standard umask 022, Python 3.12.14 and cryptography 46.0.4, local fixture transport only. Combined log SHA-256: `bbfed9944b0072c9648ae971d133cae03a6f920f799f254537b07dd079408ae5`. A separate run with umask 077 made three legacy permission-test fixtures private and did not pass; no such claim is made. This listener has not been deployed on Render and cannot trust public proxy headers by default.

### Private Render persistent Inbox rehearsal

On 2026-11-30 at approximately 02:45 UTC, the existing private Sandbox Shell ran the [pinned synthetic receipt storage probe](https://github.com/mmxb88/Aeverix/blob/6dbf1c78e3b46c6a7c03ecdb06ca11257f331a9b/ops/render-sandbox-ingress/durable_receipt_probe.py). It verified the actual persistent mount and executed the exact Inbox implementation (SHA-256 `d59bdb9e86d64099f7954555f4998e83453b80dcaeb0cf9f47b12475d19df64f`). A synthetic signed Checkout receipt committed once and a duplicate was recognized; a changed body was refused. A separate process reopened SQLite read-only, confirmed exactly one minimal row and ran `PRAGMA integrity_check`. No raw body, signature or synthetic key was found in the SQLite file. The new owner-only temporary directory was cleaned up and existing evidence was untouched. No listener, hosted transport integration, Stripe API request, or actual Checkout was used. Shell result: `{"changed_receipt_refused":true,"duplicates":1,"independent_process_verified":true,"mode":"synthetic","persistent_mount_verified":true,"queued":1,"raw_retained":false,"rows":1,"status":"ok","stripe_calls":0,"webhook_armed":false}`.

### Render private TLS hop verified

On 2026-11-30 02:53:06 UTC, the existing free public Render Sandbox deployment `dep-dc6e9t4ipgvc73cmb34g` authenticated a temporary listener on the existing private Oregon service using TLS 1.2+, the exact temporary trust certificate and hostname. The private Shell independently returned `TLS_PROBE_RESULT verified` and the bounded process exited after its one reply. [Exact source](https://github.com/mmxb88/Aeverix/tree/65e39886b0fb1696bad15fa74976725b7376d96b/ops/render-sandbox-ingress) and runtime signal: `AEVRIX_PRIVATE_TLS {"error":null,"private_tls":true,"scope":"sandbox-private-tls","status":"ok","stripe_calls":0,"webhook_armed":false}`. This probe used a fixed synthetic GET marker, not a signed Stripe payload. No protected data, real credential, destination, new service, checkout, paid activation, or existing private volume change. The private certificate/key were temporary; only the public certificate was transferred. The public startup was restored to the disarmed health-only preflight.

### Bounded private Sandbox receiver

[Receiver runner](commercial/0.0.39/README-sandbox-receiver.md) only starts for the exact existing Render private service with explicit opt-in, a mounted disk, a pre-bound Checkout and an active one-session permit. Secrets are masked at entry; no Stripe API call or public listener. Tested at `610b6a9b70c35dec11ebc1c266c68a9d40968b61`: **370/370** in 31.738 s, pinned cryptography 46.0.4 and local fixture transport. New tests exercised actual loopback TLS with duplicate delivery to one SQLite row and exact Render service/mount guards. Combined log SHA-256: `aca9f46463fd868c4c8f39834f0a54d78e4cac06ee04cc953e0eb41d6b0b03ef`. The hosted receiver was not armed and no new Stripe checkout ran. The public managed TLS boundary must still be configured and verified before the real Sandbox test.

### Public Render Sandbox route deployed disarmed

[Sandbox Edge](commercial/0.0.39/server/sandbox_render_edge.py) permits only the exact managed Render service for the Sandbox route, discards forwarded scheme and identity headers, validates the original signed request, and uses an independently pinned private TLS certificate to forward the original bytes. It acknowledges only after the private receipt endpoint returns a durable acknowledgement. Scope is one prebound Sandbox Checkout, not a production ingress. In the local test bed the private TLS receiver's simulated write failure returned 503, unchanged valid fixtures acknowledged through to a single row, and the disarmed path refused a partial configuration. **373/373** in 31.679 s, pinned crypto 46.0.4, fixture transport, tested code on `8a37e8137e7f5f379519e031d895bb83734ec373`. Log SHA-256: `be42725b77ee895e81a6fbdaac9e7d9084cf573f05a63185455453fcbf0d57c9`.

The exact public Free service deployed commit `f13f9d9c43245d5c298c7a53eba03824e2ac2d9a` in `dep-dc6ee3ei0phs738n61og`. Runtime log at 03:02:42 UTC: `scope=render-sandbox-edge, armed=false, live=false`. Independent HTTPS health returned `scope=sandbox-only`, and harmless synthetic POST to the exact route returned 503 as intended while disarmed. No endpoint was registered, private service not redeployed, no live configuration, payment or Checkout changed. Binding the hosted receiver and one fresh Sandbox session, then testing receipt→licence→download, is still required.

### Isolated private Sandbox pilot state provisioned

2 bootstrap regressions verify owner-only files, audited starting state, durable reopen and refusal to overwrite an existing path. **375/375** local tests in 32.996 s, fixture transport, pinned cryptography 46.0.4; log SHA-256 `975cffd7083938bd070db311eaa940e24ece7dc2fa184d74eac7aa14c1d0b034`, tested tree `9a4b8feaf039aa3b60c8b3aa6737f908a4543116`. On the exact existing private Render service, deployed the source capsule from `b95c310ce4fdebc795b8fbb6f0a53c156fbbcc88` using the existing startup and persistent disk; familiar synthetic rehearsal remains separate. The real private Shell then returned `Private Sandbox state ready; no provider calls.` on a fresh owner-only path. Stripe Sandbox's single active USD 19 monthly price was read back and one new synthetic test Customer without email or payment data was created separately. No Checkout, charge, subscription, live setting, webhook endpoint or production activation occurred. The exact Checkout write credential must be limited to Checkout Sessions, with narrowly scoped read access for entitlement checks; no broad permission template was saved.

### One unpaid Stripe Sandbox Checkout bound on Render

The first Stripe Sandbox POST created a session, but the app rejected the returned URL format and did not bind it locally. The official API readback showed exactly one open unpaid Sandbox subscription Checkout for the approved synthetic customer and one line item at the exact USD 19/month Sandbox price, no discount or tax. The provider returned the exact session under `https://checkout.stripe.com/g/pay/…`, not the previously allowed `/c/pay/` path. The reviewed patch accepts only those two fixed paths on that exact origin, the matching session ID and bounded opaque fragment. **376/376** local in 33.051 s at `819d6fc723080151371efec0abc3fc8f19e6dcfd`; log SHA-256 `91a430b3a34b6b91701813c00ae52c752c65a4bf4720a2b43e378352004a726e`.

Exact amended capsule deployed privately from `8158647a942eb2e63bae5938b9186e4af93d901c`. The Render operator verified the hash of the same durable intent and reused its original provider idempotency key. The Shell returned `Same unpaid Stripe Sandbox Checkout bound and saved privately.` Independent Stripe listing still returned exactly one, the original, open/unpaid, livemode false. Its URL is in an owner-only file and not reproduced here. No payment, signed webhook receipt, license, download, Live setting, or tax configuration was changed in this run. The public webhook remains disarmed until the grant and private receiver are in place.

### Genuine bound Stripe Sandbox Checkout, private license and download verified

One previously bound test subscription Checkout completed using a Stripe test card on 2026-11-30. Stripe GET returned `livemode=false, status=complete, payment_status=paid, amount_total=1900, currency=usd` with a distinct invoice and subscription. There was no second Checkout or real payment. Initial delivery of `checkout.session.completed` returned HTTP 400. After the narrow UTF-8 JSON media type compatibility patch (exact private ops source `aeba10a35ed1b70900673dfd2d309fea7745fdf7`, deploy `dep-dc6erd0u01pc73c5k5cg`), two Stripe resends of the same event returned 204 at 03:31:57 and 03:32:09 UTC. The private receiver reported one matching durable SQLite row. No raw provider body, session URL or key is saved here. Updated local suite: **376/376** at `634deb6c08d92061a5cf57f0c277a54150098b30` in 31.754 s; log SHA-256 `1f85a9a3677f46ba79096954f0e05f1e44288a89a42aaadfccb0ee802f790a5c`.

Scoped claim rechecked the paid transaction through Stripe HTTPS and furnished one private invitation. The [actual private TLS delivery probe](https://github.com/mmxb88/Aeverix/blob/51be524f6e28124f322abb1fb696f0e1e7fb0cee/commercial/0.0.39/prove_bound_checkout_delivery.py) passed its Ed25519 verification and pinned Professional ZIP digest checks. Its final assertion at line 80 incorrectly expected the audit count to stay unchanged after access, so the original probe did not print its success JSON. An independent read-only check authenticated the durable audit chain and returned exactly three allowed rows (`invite`, `license_issue`, `download`) and one invitation database row. No assertion about the unprinted GET count is made. This verifies the private authorized buyer rehearsal, not public customer self-service or a real sale.

Cleanup: disabled the exact temporary Sandbox destination; Stripe dashboard confirmed the temporary restricted test key is no longer listed after expiry. The public service's five temporary variables and CA file were removed and a disarmed redeploy was requested (`dep-dc6euph7lnhs73euost0`). Private receiver stopped, only its temporary connection files were cleared, and receipt/audit evidence retained. No tax setting, Stripe Live account, real checkout or production sales activation was changed.

### Production customer identity mapping candidate

[Private Live buyer directory](commercial/0.0.39/README-live-buyer-directory.md) maps one server-verified issuer/subject to one independently confirmed Live Stripe customer using a local keyed pseudonym. It does not store emails or identity tokens and rejects foreign issuers/audiences, sandbox customer evidence, ambiguous or disabled mappings. **379/379** tests in 33.752 s with synthetic identities/provider responses, exact tree `e618cc8604f76abce2a57b3742142d480e12f904`; log SHA-256 `889a4adbce818f233845962edfc3f8aa04c697d472777d6aa77a5e1b2e31707a`. This is a binder input, not login or a purchase route. Render inventory contained a static official site and three specifically Sandbox services, no identified dedicated public productive gateway with a persistent disk. The existing Sandbox service stays separate. No identity service registered, Live Stripe request, deployment, paid service, or checkout activated in this pass.
