# AEVRIX 47a767d — confirmation des quotas cgroup v2

SHA exact `47a767dd3e0ae0c3a5f475d0065109611b6ff7a6`, parent `d90a8149c451d5908415c2e0c35be387c4705131`, arbre `0fb48bb618139cc4c4ffcd75349a683ea0ea65e1`, 349 blobs. Debian WSL2, Go 1.23.12, UID 995, quatre verrous, source en lecture seule, réseau isolé, quota CPU 150 %, mémoire 1280 Mio.

- 2/2 ciblés sous race (14 sous-cas, plus le test d’inconnu), Go Vet et validateur original 21/21, 685 événements Go sous race, 3 C99 et 3 MCP.
- Durée 81,239 s, CPU cgroup 89,096 s, pic 609517568 octets; zéro OOM/swap.
- ZIP (31 entrées) SHA-256 `b7b706bf3f432393aedb75b9bafd61f4d003797b5960926e3373d5dcfb2828b7`; rapport SHA-256 `cc7bf6f7c83e908baf94b234977633b9699a77fa706642620b31d2c8e6dffa8b`; bundle Git vérifié `8ff5e0c76cba4dcf9c248b7179c7cc5e4ea58ec835e064e3cfdf1e2257d6f004` non inclus.

Les cas sont synthétiques; pas de preuve d’atomicité, de plafond exact ni de validation cloud réelle. Aucun benchmark, promotion, fusion, changement commercial, Action ou frais.
