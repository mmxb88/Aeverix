# AEVRIX 7fd9d35 — regroupement adaptatif privé validé

- SHA exact `7fd9d355d12328ab31729e3d36ca5917b297cfac`, parent `d326f5973e145afe869ce6e4a4ededc0f0f7a6c1`; arbre `4470db547bb35ee0601233554398a8d50e447c28`; 330 blobs Git vérifiés.
- PC Windows, Debian WSL2, Go 1.23.12, UID 995, quatre verrous, réseau isolé, source en lecture seule, CPU 150 %, mémoire 1280 Mio.
- **5/5 tests ciblés sous race** : 390 couples jeu/mode avec deux chemins, soit 780 évaluations comparées; même fuel et résultat, limites et refus attendus, admission et récupération sous pression simulée, bail et fermeture, annulation, séparation de la frontière publique et 640 appels concurrents. Go Vet passé.
- Validateur d’origine **21/21**, 648 événements race (19 planificateur, 563 cœur, 66 passerelle), 3 MCP et 3 C99. Durée 85,627 s; CPU cgroup 93,674 s; pic 616136704 octets; zéro OOM et swap.
- ZIP (31 entrées) SHA-256 `ccb98257a360ea3a96adb4154492e3560019f894498a3e8f56c819a853b84b83`; rapport SHA-256 `c31a01bff5d3ae3ddf3dd7d3be34145dea15ad7fc519dac05fc5fda42e132890`; bundle Git SHA-256 `1432b9b2a5f3cf292190bc000d333051a0395ffba4585c2b8a6f5366209c24a9` non inclus.

Aucun benchmark, aucun gain physique revendiqué, runner hébergé, frais, fusion, promotion ou changement commercial.
