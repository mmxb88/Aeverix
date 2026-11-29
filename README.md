# Aeverix — récupération partielle

Ce dépôt privé contient les fichiers récupérés du projet original AEVRIX après la suspension de son compte GitHub. Il ne constitue pas une restauration intégrale du moteur.

- `professional/0.1.3-pre/` : neuf fichiers originaux du prototype Capacity Advisor, vérifiés par empreinte Git.
- `archives/` : archive ZIP originale, SHA-256 `2c05a7bdd3a4a7e1605688a086105a2ade394c0cd22064033027611592ae8195`.
- Le moteur Go, son historique Git, les binaires natifs et le site original restent à récupérer depuis les sauvegardes locales ou un export autorisé.

Le prototype est une édition de prévisualisation Sandbox, pas un produit commercial finalisé. Aucun secret Stripe, aucune configuration client privée et aucun workflow GitHub Actions ne sont importés. Tests à exécuter localement. Ne pas activer le déploiement automatique.

## Récupération complémentaire

Voir [l'inventaire de récupération](recovery/README.md) pour les dépendances Stripe et les fragments Go historiques. Le module Professional a réussi 46 tests locaux ; la distribution Go complète reste à retrouver. Aucun workflow ajouté.

Additional historical billing and Stripe lookup sources are preserved in `recovery/legacy-go/`; provenance and missing native distribution reference are documented in the recovery inventory. Original Go engine and full build remain unavailable.

Protected download handler, delivery tests and administrative invitation command/tests have been archived in `recovery/legacy-go/`. They are not yet a buildable server; original compiler and full history remain missing.

Additional historical licence acceptance and archive tests (3 files) are preserved in the recovery inventory. No new Go test execution or complete engine recovery is claimed.

## Original engine recovery

See [local recovery instructions](recovery/LOCAL-RECOVERY.md) and the read-only `recovery/find_original.py` discovery utility. Seven retained archives checked; 46 Professional tests rerun successfully. No original engine found in the retained archives.
