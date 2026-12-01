# AEVRIX 21db228 — Debian WSL2

- SHA exact : `21db228b33f6c68b7c08f51c08c07157285d9cbb` ; sous-arbre du validateur `aa37343fadc15ccbd63570c39bf30787447f422c` ; 279 fichiers contrôlés.
- Exécution sur le PC Windows de Maher (Debian WSL2), Go 1.23.12, UID 995, quatre verrous, réseau isolé, source détachée en lecture seule, CPU 150 %, 1 280 Mio.
- Validateur d'origine : **21/21** ; 569 événements race, 3 MCP et 3 C99. Statut : passed.
- VM : six tests avec détection de courses, dont parité de l'interpréteur (768 cas de fuel, 600 générés), permissions, budgets cumulatifs, annulation, absence de résultat partiel et 640 appels concurrents.
- Fuzz : 69927 exécutions en 10 s; Go Vet réussi.
- CPU cgroup : 98.621 s ; pic mémoire : 633176064 octets ; 0 OOM/swap.
- ZIP (32 entrées) SHA-256 : `07ddee0f66d59e4927e89e2f802abd4d1b80f0a148d1c674abff06b15fb52f72` ; rapport original : `bde716ae626237a29c5a8665e8108e12b8749f59b5d666b7a89626668c1ec471`.

Rapports et journaux seulement, sans code ni secrets ; pas de runner, frais, fusion ni changement commercial.
