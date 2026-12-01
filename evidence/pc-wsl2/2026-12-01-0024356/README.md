# AEVRIX 0024356 — correction de la frontière publique validée

- SHA exact `00243560e12ba179f46902ce791d3be47d27d396`, parent `eac5ae473b7105ec1a834dfa62938a8827b2663e`; arbre comparé `dab7339fc8e6ad825426aab6cf4439f5d77f33f8`; 306 blobs vérifiés. Ancêtres non certifiés séparément.
- PC Windows, Debian WSL2; Go 1.23.12, UID 995, quatre verrous, réseau isolé, source détachée en lecture seule, quota CPU 150 % et mémoire 1280 Mio.
- Tests ciblés avec détecteur de courses : **86 PASS, 0 échec**. Les quatre tests de frontière confirment 84 cas de rejet et 12 homonymes locaux légitimes. L'ancien test de rejet passe; les chemins privés conformes ainsi que les caches et API liées sont couverts. Go Vet passé.
- Validateur original **21/21**; 611 événements race (19 planificateur, 526 moteur, 66 passerelle); 3 MCP et 3 C99. 79,215 s mur; 86,164 s CPU cgroup; pic 585777152 octets; zéro OOM/swap.
- ZIP (31 entrées) SHA-256 `90086c3664e2fec573f155eceed1e36a7852ffb4c51d79337057cadcb5931aa0`; rapport `46ce6c3c0a5118e814250d3a43aade49275d407c7a1db62fa6a62c0441f869ad`; bundle Git validé avant l'exécution, SHA-256 `f0be3052cef037bd2e90ff4fcc1ac14b4be2ca69ae67f887541c93fbec566138`, non inclus.

Aucun nouveau benchmark, runner hébergé, coût, fusion, promotion ou changement commercial.
