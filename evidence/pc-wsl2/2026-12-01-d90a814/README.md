# AEVRIX d90a814 — cohérence de l'appartenance cgroup v2

Exact `d90a8149c451d5908415c2e0c35be387c4705131`, parent `b21a372541181dae8536816990abbe03f0654428`, arbre `16600582097cee7262487b803099f31ba8a45b78`, 346 blobs. Debian WSL2, Go 1.23.12, UID 995, quatre verrous, source RO, réseau isolé, CPU 150 %, mémoire 1280 Mio.

- 9/9 sous-cas synthétiques ciblés sous race (stabilité, migration observée, changement hybride, lectures invalides avant/après); Vet réussi; validateur original 21/21, 669 événements Go, 3 C99 et 3 MCP.
- Durée 76,426 s, CPU cgroup 83,345 s, pic 621993984 octets; zéro OOM et swap.
- ZIP (31 entrées) SHA-256 `d8f55508d8fa086d264d140a683a7c6c93cd550fd76327fbc0ceda5ebbeb40df`; rapport SHA-256 `80ac40d79011ef28d5ba76527050bbe8362c575b5a5e258af209054fff9199da`; bundle Git vérifié `c0fc1cb0b11e884ebd304dd0516cca8b1d918b2ec2374f851a799395b5f360d9` (non inclus).

Ne démontre pas d'instantané atomique, stabilité de quota dans un même groupe ou comportement en cloud réel. Aucun benchmark, promotion, fusion, changement commercial, Action ou frais.
