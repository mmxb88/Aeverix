# AEVRIX b4795b5 — jointure adaptative privée validée

- SHA exact `b4795b5d015dc03dcda1f9d9796bb033dfe37df5`, parent `7fd9d355d12328ab31729e3d36ca5917b297cfac`; arbre `a31798254afc2290b4a4118d3a3524ad8ea28c79`; 334 blobs vérifiés.
- PC Windows, Debian WSL2, Go 1.23.12, UID 995, quatre verrous, réseau isolé, source lecture seule, CPU 150 %, mémoire 1280 Mio.
- **5/5 tests ciblés sous race** : 450 cas différentiels, budget logique identique, barrières de 64x64, 32 points d’annulation, deux moteurs, 640 appels concurrents, pression simulée, bail partagé avec le regroupement et frontière publique. Go Vet passé.
- Validateur d’origine **21/21** : 653 événements race (19 planificateur, 568 cœur, 66 passerelle), 3 MCP et 3 C99. Durée 85,287 s, CPU cgroup 93,697 s, pic 611614720 octets, zéro OOM/swap.
- ZIP (31 entrées) SHA-256 `1e11eb345b3fd67f8457bbcf0bfe800f840586bf304571a0d44974f04654720a`; rapport SHA-256 `98aeeebb64fc101b627f0aff3e2075cdec321b285b45047776e80a83237791d8`; bundle Git SHA-256 `e25d9dd3621cf64bd4c33461ce9634182311811ca7352d521cd9eb5fd7a61ada` non inclus.

Aucun benchmark, aucun gain physique revendiqué, runner hébergé, frais, fusion, promotion ou changement commercial.
