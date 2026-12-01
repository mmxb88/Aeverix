# AEVRIX eac5ae4 — échec du contrôle de compilation publique

- SHA exact : `eac5ae473b7105ec1a834dfa62938a8827b2663e`, parent `1e205d50fe334ab063ed99ce92147698671b4d64`. Les ancêtres n'ont pas été validés comme checkouts séparés.
- Exécution sur le PC Windows, Debian WSL2, sous Go 1.23.12, UID 995, quatre verrous, réseau isolé, sources en lecture seule, CPU 150 %, plafond mémoire 1 280 Mio.
- Test ciblé `go test -race -count=1 -v -run '^TestNative(Collection|Object)' .` : **62 PASS, 1 échec**. Les quatre nouveaux tests de transformations passent.
- `TestNativeCollectionLanguageRejections`, `native_collection_language_test.go:53` : `public compilation enabled`. Check a rejeté l'entrée du test; Compile l'a acceptée. Ce résultat n'établit pas que le programme résultant peut s'exécuter. Go Vet et le validateur complet n'ont pas été lancés, le premier contrôle ayant échoué.
- Durée 6,492 s; CPU cgroup 7,191 s; pic RAM 475099136 octets; aucun OOM ou swap.
- ZIP des preuves, six entrées ; SHA-256 `b6fdc731be44d981692f74ed3f704ccc4a1a85aa6db9e966599179d3f5ac4b90`.

Aucun changement du code, aucune fusion, aucun benchmark, runner hébergé, frais ou changement commercial.
