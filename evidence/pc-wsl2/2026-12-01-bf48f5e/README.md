# AEVRIX bf48f5e — sondes de ressources desktop, validation locale

- SHA exact `bf48f5e4288514b5f843e11f1831e794de67d731`, parent `b4795b5d015dc03dcda1f9d9796bb033dfe37df5`, arbre `7d7620f171b641c1cabebcdd3164e9075a44f36f`, 340 blobs vérifiés.
- PC Windows Debian WSL2, Go 1.23.12, UID 995, quatre verrous, réseau isolé, source RO, CPU 150 %, mémoire 1 280 Mio.
- **4/4 tests ciblés sous race** (logique, arithmétique, planification et fallback Linux); Go Vet passé.
- **4/4 compilations croisées** CGO=0 pour Windows amd64/arm64 et macOS amd64/arm64. Logs et empreintes des exécutables inclus, payloads pas inclus, exécutables jamais lancés. Ce n'est pas une validation du comportement natif.
- Validateur original **21/21**, 657 événements sous race (19/572/66), 3 C99 et 3 MCP. Durée 184,790 s, CPU cgroup 241,710 s, pic 931618816 octets, zéro OOM/swap.
- ZIP 36 entrées SHA-256 `32f4d86238f6f03b4dc8d54cc945c6a338dd5b99eb651ec8b696739902e54ef8`; rapport SHA-256 `5ba96697f3a9b85e20f73483bcf7d6380c55bb7b3bced2150cee989480bf87b6`; bundle Git (non inclus) `b218b7b17d6a09b5bb61b77f454b708ff452593619d7544e91707229b338026f`.

Aucun benchmark, exécution Windows/macOS native, runner hébergé, frais, fusion, promotion ou changement commercial.
