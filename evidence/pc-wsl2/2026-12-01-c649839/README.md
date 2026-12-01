# AEVRIX c649839 — jointure interne de collections validée

- SHA exact `c6498391303c1459c1946cbdfd4c9127aed1a630`, parent `7a8fc435449d9c21260d54ce89cacee6019f8119`; arbre comparé `a776574ea981ec3f36fab974a0c94af69011034f`; 319 blobs vérifiés.
- PC Windows, Debian WSL2; Go 1.23.12, UID 995, quatre verrous, réseau privé, source détachée en lecture seule, quota CPU 150 % et mémoire 1280 Mio.
- **6/6 tests ciblés sous race** avec timeout 90 s : parité exacte, clés typées et composition, refus publics et opération privée, limites, budgets, atomicité, annulation, 128 cas générés sur deux moteurs et 640 appels concurrents. Go Vet passé.
- Validateur original **21/21**; 633 événements race (19 planificateur, 548 moteur, 66 passerelle); 3 MCP et 3 C99. 84,940 s mur; 92,140 s CPU cgroup; pic 601186304 octets; zéro OOM/swap.
- ZIP (31 entrées) SHA-256 `b889bcb0e8f349877619cf9c4fac3838d2ebfea506715278bee37d58165a72ea`; rapport `08bde3ebbc9ef0c78c98bbd219555b8ea4c0585c567429505e2659f7f2b179c7`; bundle Git SHA-256 `009c4d49eddb1d4d03bd2f4edf078e834b87957051fc10ac72e804a77710b581`, non inclus.

Aucun nouveau benchmark, runner hébergé, coût, fusion, promotion ou changement commercial.
