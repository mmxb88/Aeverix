# AEVRIX PR #25 — validation Debian WSL2, interpréteur privé d’objets

- SHA exact : `cb14720a6e2197ef4877e06d5b97500c0d4d55b6`; parent `5897d084971788778e956ead2ab42a44c43b47da`.
- Arbre expérimental `b8941219b254bb4fc6f2213a35b230347c6e8e86`, 276 fichiers comparés aux blobs Git.
- PC Windows (exécution sous Debian WSL2), Go 1.23.12, UID 995 non privilégié, réseau isolé, sources en lecture seule, quatre verrous. Quota CPU `150000 100000`, plafond mémoire `1342177280` octets. Durée du service : 90,312 s, pic 700 674 048 octets (668,2 Mio), pas d’OOM ni de swap.

| Vérification | Résultat |
| --- | --- |
| `go test -race -count=1 -v -run '^TestNativeObjectInterpreter' .` | 5 fonctions et 6 sous-cas budgétaires réussis. |
| Interpréteur privé | Sorties et fuel scalaires identiques aux API anciennes, objets imbriqués avec sélection, budgets cumulatifs de nœuds et octets, limites de fuel/sortie et refus sans résultat partiel. Annulation et isolation concurrente passent. Check/Compile/Run publics restent fermés à la syntaxe. |
| `FuzzNativeObjectInterpreter` (10 s, 2 workers) | 33 279 exécutions, PASS. |
| `go vet ./...` ciblé | Passé. |
| Validateur d’origine au SHA exact | 21/21; 557 tests et sous-tests sous race (19 planificateur, 472 cœur, 66 passerelle), 3 essais C99 et 3 MCP. |

Le ZIP contient 32 entrées : journaux bruts, rapport, manifests, compteurs et lanceur. SHA-256 ZIP : `93ca855af0b5ca6e04cb559ee4596f177e94835bf52803ce91a83abfb48c6332`. SHA-256 du rapport d'origine : `e8478c1102cfb674bdc84ae8c9c92d70c35b0a80ae6d53e8e467ceab6c14b625`. Bundle Git, SHA-256 vérifié sur Windows puis Debian : `a43e787649c9820e04909f109a3f2dd216a6b68eaf496e0cf095dba503265f52` (non inclus).

Aucun nouveau benchmark, runner hébergé, frais, fusion, changement au code ou à Professional.
