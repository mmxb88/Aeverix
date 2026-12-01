# AEVRIX d326f59 — transformations de collections privées validées

- SHA exact `d326f5973e145afe869ce6e4a4ededc0f0f7a6c1`, parent `c99b5ad6e208eb45089e5839e5011e5cd8968af6`; arbre `ec4499bd6de7ec3b4efc3318ce3cb9df70d0bd72`; 326 blobs vérifiés.
- PC Windows, Debian WSL2; Go 1.23.12, UID 995, quatre verrous, réseau isolé, checkout RO, CPU150 %, RAM 1280 Mio.
- **5/5 tests ciblés sous race**: fuel et stockage logique exacts, 800 comparaisons de tri stable et 1200 de regroupement sur 600 fixtures, limites de 64 lignes, refus/permissions/débordements, 64 points d'annulation, frontière publique/homonymes locaux et 640 appels concurrents. Go Vet passé.
- Validateur original **21/21**, 643 événements race (19 planificateur, 558 cœur, 66 passerelle), 3 MCP et 3 C99. 79,735 s mur; CPU cgroup 86,907 s; pic 600772608 octets, zéro OOM/swap.
- ZIP (31 entrées) SHA-256 `2e5f2863bf348c73e93754610fcbf2f9bdae287aed63e0aad6e2f73d254e5f21`; rapport SHA-256 `82aecbf507b1f5d1e72c4e5daba315a7c8f8f4f6596c326a1b463e157bfa16bf`; bundle Git SHA-256 `116d97d3f3b739b406f9cb8c8a101f576bb099f6b26d4839f7d6031324846d2a` non inclus.

Aucun nouveau benchmark, gain de performance revendiqué, runner hébergé, frais, fusion, promotion ou changement commercial.
