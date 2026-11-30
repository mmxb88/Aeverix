# AEVRIX PR #25 — validation Debian WSL2, vérification statique privée

- SHA exact : `5897d084971788778e956ead2ab42a44c43b47da`; parent `fdde2de8837ccf829c0d4a6182ac264f5a6c696e`.
- Arbre expérimental `77b874c2457dfd8d62d1cab5becfcfcbb5a36d19`, 273 fichiers comparés aux blobs Git.
- PC Windows (exécution sous Debian WSL2), Go 1.23.12, UID 995 non privilégié, réseau isolé, sources en lecture seule, quatre verrous. Quota CPU `150000 100000`, plafond mémoire `1342177280` octets. Durée du service : 85,737 s, pic 734 380 032 octets (700,3 Mio), pas d’OOM ni de swap.

| Vérification | Résultat |
| --- | --- |
| `go test -race -count=1 -v -run '^TestNativeObjectStatic' .` | 5 fonctions réussies : les 4 nouvelles et `TestNativeObjectStaticPath` préexistante, dont 18 sous-cas de rejet |
| Types imbriqués, limites sémantiques, acceptation scalaire et verrou public | Réussis; l’ancien code scalaire reste accepté et Check/Compile/Run refusent la nouvelle syntaxe d’objet |
| `FuzzNativeObjectStatic` (10 s, 2 workers) | 60 409 exécutions, PASS |
| `go vet ./...` ciblé | Passé |
| Validateur d’origine au SHA exact | 21/21; 540 tests et sous-tests race (19 planificateur, 455 cœur, 66 passerelle), 3 essais C99 et 3 MCP |

Le premier prévol a rejeté le SHA parent substitué à tort dans le lanceur avant exécution. Le second a conservé les mêmes contrôles avec les deux SHAs exacts. Aucun résultat du prévol refusé n’est compté.

Le ZIP contient 32 entrées : journaux bruts, rapport, manifests, compteurs et lanceur. SHA-256 ZIP : `4566848975cee883b64c791f1d9f4f23dd13d6c78ba29a2d6682a9392c1c1553`. SHA-256 du rapport d'origine : `a9200b4a129235bb83b885c511bb3f31c7ff78f22d1b5bdff1ad21ea4b6c8050`. Bundle Git, SHA-256 vérifié sur Windows puis Debian : `12fb3145ad51608d11e7d0653c764282b429032e17220ed44ec8df1e52ecb2e7` (non inclus).

Aucun nouveau benchmark, runner hébergé, frais, fusion, changement au code ou à Professional.
