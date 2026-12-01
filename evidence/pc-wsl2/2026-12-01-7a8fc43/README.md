# AEVRIX 7a8fc43 — contrôleur intégré validé

- SHA exact `7a8fc435449d9c21260d54ce89cacee6019f8119`, parent `00243560e12ba179f46902ce791d3be47d27d396`; arbre comparé `eb0426cf201f6f0607e92edc7f240c0ba11d8d2e`; 315 blobs vérifiés.
- PC Windows, Debian WSL2; Go 1.23.12, UID 995, quatre verrous, réseau isolé, source détachée en lecture seule, quota CPU 150 % et mémoire 1280 Mio.
- **5/5 tests ciblés sous race** avec timeout 90 s; récupération, plafonds partagés, rétention des programmes, drainage de 32 admissions et annulation, fermeture pendant une compilation en vol, 17 répartitions et 512 opérations concurrentes validées. Aucun blocage observé dans cette suite; ce n'est ni une preuve générale d'absence de deadlock ni une mesure de gain de performance. Go Vet passé.
- Validateur original **21/21**; 627 événements race (19 planificateur, 542 moteur, 66 passerelle); 3 MCP et 3 C99. 86,263 s mur; 93,796 s CPU cgroup; pic 591437824 octets; zéro OOM/swap.
- ZIP (31 entrées) SHA-256 `f532eb29cd8cf7fcaec7b89145fc35bcabf47d93bc8c40b9446605711e9edbae`; rapport `56c7cad93d26a19ad23252888fda608fa2f45c663a2dffa6f6028a6d60ec02c0`; bundle Git validé avant l'exécution, SHA-256 `7fc771a7969c840310e8b27d3a1b3601af34a1b30bc2741afd903544aca77412`, non inclus.

Aucun nouveau benchmark, runner hébergé, coût, fusion, promotion ou changement commercial.
