# Résultats mesurés

Relevé automatique du 22/12/2026 à 11:41 UTC, dataset synthétique `demo-d07f295f5a`, du 2026-11-07 au 2026-12-18 ; ventes simulées en direct comprises jusqu'au 2026-12-22.

| Indicateur | Valeur |
| --- | ---: |
| Boissons servies (caméra) | 26 272 |
| Boissons facturées (caisse) | 24 979 |
| Écart sur les heures comparables | 1 336 boissons, 5,09 % |
| Chiffre d'affaires net | 371 531,05 MAD |
| Panier moyen | 25,80 MAD sur 14 403 tickets |
| Anomalies à vérifier | 145 |
| Heure de pointe | 18 h |

| Modèle (jeu de test) | MAE | RMSE | R² | RMSE validation |
| --- | ---: | ---: | ---: | ---: |
| Gradient Boosted Trees | 3,69 | 4,71 | 0,523 | 5,74 |
| **Random Forest** (retenu) | 3,63 | 4,75 | 0,515 | 5,50 |
| Référence : moyenne historique | 3,72 | 4,94 | 0,476 | 5,58 |
| Référence : semaine précédente | 5,71 | 7,35 | -0,161 | 7,12 |

| Tests | Total | Réussis | Échoués | Ignorés | Durée |
| --- | ---: | ---: | ---: | ---: | ---: |
| Unitaires | 40 | 40 | 0 | 0 | 45 min |
| Intégration | 22 | 22 | 0 | 0 | 3 min |

Le jeu de test couvre 248 heures, du 2026-12-13 au 2026-12-18. L'entraînement final utilise 1 428 lignes.

## Qualité

| Chemin | Lignes reçues | Acceptées | Rejetées | Doublons écartés |
| --- | ---: | ---: | ---: | ---: |
| batch | 66 414 | 66 167 | 247 | 341 |
| stream | 4 368 | 4 365 | 3 | 644 |

## Volumétrie du lakehouse

| Couche | Tables | Lignes | Taille (Mo) |
| --- | ---: | ---: | ---: |
| Bronze | 3 | 68 753 | 7,85 |
| Gold | 25 | 75 152 | 4,44 |
| Quarantaine | 1 | 248 | 0,08 |
| Silver | 6 | 68 303 | 5,92 |

## Réconciliation Lambda

`both` : donnée reçue par les deux chemins et comptée une seule fois.

| Fait | Origine | Lignes |
| --- | --- | ---: |
| Services | batch | 25 376 |
| Services | both | 609 |
| Services | stream | 287 |
| Lignes de vente | batch | 22 914 |
| Lignes de vente | both | 1 049 |
| Lignes de vente | stream | 256 |

## Streaming

6 micro-lots traités, durée médiane 106,6 s, maximum 291,4 s. Latence d'arrivée dans Bronze (médiane des p95, hors relecture de l'historique) : 78,0 s, sur 2 664 messages.

## Dernière exécution batch

| Étape | Statut | Durée (s) | Lignes |
| --- | --- | ---: | ---: |
| check | success | 0,1 |  |
| generate | success | 0,7 | 92 715 |
| sources | success | 0,1 |  |
| load_pos | success | 0,3 | 645 |
| bronze | success | 22,9 | 0 |
| silver | success | 15,1 | 0 |
| reconcile | success | 15,5 |  |
| gold | success | 52,9 |  |
| cube | success | 21,9 | 7 239 |
| features | success | 8,2 | 3 096 |
| predict | success | 28,6 | 998 |
| publish | success | 18,4 | 25 |
| metrics | success | 7,6 | 212 456 |
| report | success | 0,1 |  |

## Airflow

Exécution `airflow-livraison-20261219` : 18 étapes réussies, 50,7 min de traitement cumulé.
