# Recover the original AEVRIX locally (no network)

The original engine and native distributions are still missing. This recovery procedure is new tooling, not original AEVRIX source.

1. Run `python recovery/find_original.py <local directories>` on Windows and separately inside WSL2. Suggested directories: the user's home, Codex workspaces and local development folders. Include the old Go module cache if present. This reads local files and prints candidate paths, not their contents; no GitHub or network access. Review results locally before sharing, since paths may be private. A zero result is not proof of absence, particularly if directories were skipped or inaccessible.
2. For each candidate original Git working copy, first preserve the entire repository directory including .git, untracked files and linked worktree/common Git directories to a private backup location. Do not reset, clean, fetch, prune or garbage-collect.
3. Run `git -C "<original>" rev-parse HEAD` and `git -C "<original>" fsck --full` against the backup. A working tree alone may not include every object; a linked worktree needs its common Git directory too.
4. Create a private bundle from the backup with `git -C "<backup>" bundle create "<absolute-private-path>/aevrix-original.bundle" --all`; verify it with `git -C "<backup>" bundle verify "<absolute-private-path>/aevrix-original.bundle"`. Bundles include referenced history, not all dangling objects or uncommitted files. Preserve original backup independently.
5. Review secrets, private commercial files, history and workflow files before publishing anything. Do not push or redeploy automatically; the user requires no GitHub Actions. Share only a sanitized inventory first.

## Verified retained archive inventory

CRC integrity verified in the local environment; the hashes below describe the actual available copies, not independently authenticated complete engine releases.

| Archive | SHA-256 |
| --- | --- |
| Aevrix-Capacity-Advisor-pre.zip | 4cab47b69ecd7b138ec829678ec6ae227e7674428dc334cc3617ea5e5bbe5939 |
| Aevrix-Capacity-Advisor-0.1.1-pre.zip | cab1ec474031242eedd3919ac1de1b64870d58a77e2eb8f5ea3d3055316720d1 |
| Aevrix-Capacity-Advisor-0.1.2-pre.zip | 4d12c5806d86d965a288ed681dfc8efa54df2e2d09e00bd2f8b805c04b84948d |
| Aevrix-Capacity-Advisor-0.1.3-pre.zip | 2c05a7bdd3a4a7e1605688a086105a2ade394c0cd22064033027611592ae8195 |
| Aevrix-Sandbox-Validation-Prive.zip | b7a9d94fd6ea41507d2450162d22d068763183d0f5591dd791b3be4e48e8bba1 |
| github-actions-artifact-15259196912.zip | e42774ac7c3410f4f98682a849ad385b0f96301df5637e66a6887e966c00a233 |
| Aeverix-recuperation-partielle.zip | d468953829ef80e1dd281cbcc9aa3e05ffa9a24ac3698badf0d20987fdfa3944 |

Private configuration and client identifiers are excluded from the repository. The two Go metadata files match the original saved artifact byte-for-byte by Git blob ID. A fresh isolated extraction of Professional 0.1.3-pre passed 46 tests using cryptography 46.0.4. No Go tests or native build claimed.
