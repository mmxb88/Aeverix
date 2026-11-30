# AEVRIX PR #25 — validation Debian WSL2, syntaxe privée des objets

- SHA exact : `fdde2de8837ccf829c0d4a6182ac264f5a6c696e` ; parent `ca7ba3fd3fa014d6d2d990f2ce34385958ed491b`.
- Arbre validé : `25cadc78b504cc7d6457512f4e59da338a3c6419`, 270 blobs source vérifiés par le validateur original.
- Exécution sur le PC Windows du propriétaire, Debian WSL2, Go 1.23.12, quatre verrous, compte non privilégié UID 995, réseau isolé et sources en lecture seule. CPU : `150000 100000` ; mémoire : `1342177280` octets ; pic : 728 059 904 octets (694,3 Mio), sans OOM ni swap. Durée du service : 89,728 s.

| Vérification | Résultat |
| --- | --- |
| Syntaxe privée, rejets, limites, compatibilité, avec `-race` | 4/4 |
| `FuzzNativeObjectProgramSyntax`, 2 workers, fenêtre demandée 10 s | 56 255 exécutions, PASS |
| Go Vet ciblé | Passé |
| Validateur d’origine, commit exact | 21/21 ; 512 tests et sous-tests détectés sous race (19 planificateur, 427 cœur, 66 passerelle) |
| Smokes du validateur | 3 C99 et 3 MCP, tous réussis |

Le lot confirme les contrôles de syntaxe privée et la compatibilité publique existante. Il ne démontre pas que la syntaxe est exposée ou exécutable. Aucun nouveau benchmark, runner hébergé, frais, fusion, changement de code ou de Professional.

Le ZIP de 32 entrées contient les journaux bruts, le rapport, les manifests, les compteurs et le lanceur exact. SHA-256 ZIP : `84effc51093bd4844b6d4607fdcaab4c31f921ad09e47bebd81c7d7f89f144a3`. SHA-256 du rapport original : `7e960c1b4022b310f1ab21773544a8053998bca7f595fd2b7eb452ca8835f25a`. Bundle Git vérifié par SHA-256 sur Windows puis Debian : `a0c5b53140e267b6a88e6bf32667daf73526b9c228fceb4c232b331feb0e1aab` (bundle non inclus).
