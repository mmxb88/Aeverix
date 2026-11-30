# AEVRIX PR #25 — réplication 1 worker (Windows / Debian WSL2)

**Conclusion : le ralentissement de +19,9 % n’est pas reproduit.** Les 45 paires se terminent et les 45 000 réponses mesurées sont identiques octet pour octet entre les révisions et les trois régimes. Le cache froid montre un petit écart à surveiller, pas une cause démontrée pour le +19,9 %.

- Référence : `047ce775e515738b15510166d69fc52420f6bb42`.
- Candidat et tête de la PR #25 au contrôle : `d95a176ebcac48b93fe50670ab1bff8290a5fe00`.
- PC : Intel i7-6700HQ, Debian WSL2, noyau 6.18.58.1-microsoft-standard-WSL2, Go 1.23.12, Python 3.13.5. Compte non privilégié et réseau isolé; verrous des relais partagés tenus. Cgroup v2 `cpu.max=150000 100000`, `memory.max=1342177280`; 243 953 664 octets au pic (~232,65 Mio), aucun OOM ni swap.
- Même charge originale et mêmes binaires vérifiés que les deux essais historiques. Chaque régime : 15 paires alternées A/C puis C/A, 500 requêtes mesurées par binaire, un worker, GOMAXPROCS=2. Le régime chaud a 24 requêtes de préchauffage non comptées par processus.

| Régime | Médiane référence (ms) | Médiane candidat (ms) | Rapport des médianes | Médiane des écarts appariés | Candidat plus lent |
| --- | ---: | ---: | ---: | ---: | ---: |
| Froid (processus neuf, se réchauffe pendant les 500 appels) | 276,795 | 279,074 | +0,82 % | +2,79 % | 11/15 |
| Chaud (24 appels de préchauffage hors durée) | 259,748 | 254,070 | −2,19 % | −2,22 % | 6/15 |
| Cache désactivé | 466,022 | 450,124 | −3,41 % | −4,85 % | 6/15 |

Le premier lot isolé, 5 paires, donnait 347,778→416,919 ms (+19,88 % en rapport des médianes), mais seulement 3 paires sur 5 étaient plus lentes. Le lot complémentaire de 16 paires à processus neuf donne +1,34 %. Sur les nouvelles paires froides, 11/15 est descriptif; test du signe bilatéral exact p=0,118 (ne prouve pas l’absence d’un petit effet). Ne pas attribuer la variance à l’OS ou au code sans preuve. La mémoire RSS est reportée par processus, pas la taille du cgroup.

## Attribution et prochaine correction

Le `profile_engine.py` original du candidat a été lancé sur les deux checkouts propres et exacts, avec collecte séparée CPU et allocations (typé/structuré). Résultats des passes CPU instrumentées : typé 7 672→6 954 ns/op et 5 480→4 968 octets/op; structuré 9 414→7 929 ns/op et 7 489→6 025 octets/op. Ce profil mesure le moteur interne avec cache actif et ne profile pas la latence totale du processus MCP.

Différences normalisées : côté structuré, `(*BoundCache).Get` monte de 50 ms flats en part de profil (~0,9 point) alors que `ExecuteRecords` baisse de 50 ms flats. Côté typé, petites hausses pour `runtime.findObject` (+50 ms flat) et `(*typedBackend).RunWave.func1` (+40 ms flat, −120 ms cumulatifs). Une part des allocations se déplace de `decodeBoundInputs` à `decodeBoundInputsWithSchema`; le total par opération baisse. Ce sont des points d’inspection, pas des causes établies du +19,9 %. **Ne pas faire de correctif ciblé au hasard.** Si le petit écart froid se confirme, commencer par profiler de manière appariée les 12/24 premiers appels MCP, distinguer démarrage/encodage JSON/cache misses du moteur, et ne corriger qu’un delta reproductible à sortie identique.

## Reproduction et preuves

Les mesures brutes (JSON), les 8 profils Go bruts, leurs projections top/diff absolues et normalisées, les deux anciens lots, les compteurs cgroup, les hashes et le lanceur exact sont dans `evidence.zip`. SHA-256 : `c1775bc068ee3d202dcb6a48cc5ede890f46de6e0b16c62963d098542072ed2b`. Le ZIP a été vérifié au niveau CRC et contient `SHA256SUMS`. Aucun binaire de test inclus; rebuild pprof via le script d'origine.

Le froid invoque directement le banc non modifié :
```sh
python3 -I experimental/workflow-planner/corebridge/benchmark_process.py "$before" "$after" --count 500 --rounds 15 --output cold.json
```
Le chaud et le désactivé réutilisent l’alternance, la charge, la validation, la parité et les mesures du programme original; `regimes.py` remplace seulement l’adaptateur de processus pour préchauffer ou désactiver le cache. Le temps CPU et la RSS en chaud incluent le préchauffage; la durée murale l’exclut. Les durées froides incluent le démarrage et ne sont pas directement comparables en absolu aux durées chaudes. Comparaisons pprof : `go tool pprof -top -nodecount=35 [-normalize] -sample_index=CPU_OR_HEAP -base BEFORE.pprof AFTER_TEST_BINARY AFTER.pprof`. Aucun runner hébergé, aucune fusion, aucun changement de source ou de Professional.
