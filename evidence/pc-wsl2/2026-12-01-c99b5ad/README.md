# AEVRIX c99b5ad — jointure indexée privée validée

- SHA exact `c99b5ad6e208eb45089e5839e5011e5cd8968af6`, parent `c6498391303c1459c1946cbdfd4c9127aed1a630`; arbre comparé `ff2145911874486733aae41e5b2d85754bad0214`; 322 blobs vérifiés.
- PC Windows Debian WSL2, Go 1.23.12, UID 995, quatre verrous, réseau isolé, source RO, CPU quota 150 %, RAM 1 280 Mio.
- **5/5 tests ciblés sous race**, timeout 90 s : fuel exact, 450 cas différentiels, limites 64×64, annulations, garde-fou public, homonymes permis et 640 appels concurrents. Go Vet passé.
- Validateur original **21/21**; 638 événements race (19 planificateur / 553 cœur / 66 passerelle); 3 MCP et 3 C99. Durée 77,813 s; CPU cgroup 84,813 s; pic 595292160 octets; aucun OOM/swap.
- ZIP (31 entrées) SHA-256 `7c418f9abefd7df8062f0fcb317e31b14476616329ff4e04a67dea8531201ed4`; rapport SHA-256 `642d823f2d74bacf6037896fd77bb7175fb8ba8ac9f75c5191e55638ed9126a8`; SHA-256 du bundle Git validé, non inclus, `4337c134fcb82ae44501e3cf8abc2f5bc6989996f4e4295b3b4859ad6a151032`.

Aucun benchmark comparatif/historique, runner hébergé, frais, fusion, promotion ou changement commercial. Aucun gain de performance mesuré.
