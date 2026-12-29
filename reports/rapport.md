<!-- cover -->
Rapport technique
# CaféVision Big Data Analytics
Réconciliation des boissons servies et facturées, et prévision de la demande
**École Marocaine des Sciences de l'Ingénieur (EMSI)**
Filière Intelligence Artificielle et Big Data, 5e année, groupe 5IADM G5
Module Processus Décisionnel Big Data
Année universitaire 2026-2027
**Alaa BOUALI**
**Yahya CHEIKH LAHLOU**
**Yassine HANNAOUI**
<!-- /cover -->

> Toutes les données utilisées sont synthétiques. Les résultats de ce rapport ont été relevés automatiquement sur la plateforme (fichier docs/resultats.json), sur le dataset demo-d07f295f5a.

## Table des matières

<!-- toc -->

<!-- pagebreak -->

## 1. Introduction

CaféVision est un projet de vision par ordinateur existant : une caméra observe le comptoir, un modèle YOLO détecte les contenants et l'algorithme ByteTrack les suit. Quand un contenant franchit une ligne, un service est compté.

Ce comptage ne suffit pas pour décider. Il faut le rapprocher de la caisse, sur plusieurs établissements, dans la durée, avec des données qui arrivent en retard, en double ou corrigées après coup. C'est l'objet de ce projet : construire la plateforme de données qui transforme ces deux flux en indicateurs fiables.

La plateforme est un prototype complet et exécutable sur un ordinateur portable. Elle couvre la capture, le stockage, la qualité, l'analyse multidimensionnelle, la prévision, l'orchestration et la restitution.

## 2. Contexte et problématique

Un gérant sait ce qui a été payé. Il ne sait pas ce qui a été réellement servi. La différence peut venir de plusieurs causes : boisson offerte et non saisie, annulation après préparation, facturation tardive, oubli, ou simple erreur de détection de la caméra.

**Comment comparer de façon fiable les boissons servies et les boissons facturées dans plusieurs cafés, afin de repérer les écarts à vérifier et d'anticiper la demande ?**

Cette question en contient quatre autres :

- Où et quand les écarts apparaissent-ils, et lesquels méritent une vérification ?
- Quelles sont les heures de pointe de chaque établissement ?
- Combien de boissons faut-il prévoir pour la prochaine heure ?
- Peut-on faire confiance aux chiffres affichés ?

Un principe guide tout le projet : **un écart n'est pas une fraude**. La plateforme indique des points à vérifier et propose des causes possibles. Elle ne désigne jamais une personne.

## 3. Besoins

| Besoin | Réponse apportée | Utilisateur |
|---|---|---|
| Voir l'activité et les écarts d'un coup d'œil | Page Vue d'ensemble | Gérant |
| Suivre les ventes en direct | Page Suivi en temps réel | Gérant |
| Comparer cafés, produits et périodes | Pages Analyse commerciale et Exploration OLAP | Direction |
| Comprendre un écart | Page Réconciliation : causes possibles, fourchette de perte | Gérant |
| Préparer stocks et personnel | Page Prévisions IA | Gérant |
| Vérifier la fiabilité des données | Page Qualité, rapports Great Expectations | Équipe data |
| Surveiller la plateforme | Grafana, page Administration, Airflow | Équipe data |

Les contraintes techniques étaient fortes : un portable de 16 Go de mémoire sans carte graphique, aucun service cloud, et un démarrage par profils pour ne pas saturer la machine.

## 4. Sources et volumétrie

Trois sources alimentent la plateforme.

| Source | Format | Contenu |
|---|---|---|
| Caméra CaféVision | JSON, ou export CSV | Objet détecté, heure, confiance, sens de passage |
| Caisse | Tables PostgreSQL | Tickets et lignes de ticket, avec corrections |
| Historique | Fichiers Parquet | Même contenu, sur 42 jours |

L'historique est produit par un générateur reproductible. Il simule les pointes du matin et de la fin d'après-midi, les week-ends, les offres (2 %), les annulations (1,5 %), les remboursements, les remises, les boissons non facturées, les facturations tardives, les événements en retard, les doublons, les valeurs invalides, les erreurs de détection et des pannes de caméra.

Le jeu de démonstration contient 27 386 événements caméra, 14 774 tickets et 24 254 lignes de ticket, pour 3 cafés, du 07/11/2026 au 18/12/2026. Deux profils plus grands existent dans la configuration : `medium` (environ 360 000 services) et `bigdata` (environ 21,9 millions). Ils n'ont pas été exécutés sur le poste de développement.

### L'adaptateur CaféVision

Le format d'export réel de CaféVision a été étudié en lecture seule. L'adaptateur le convertit en événements normalisés, avec un identifiant stable. Il fonctionne à partir d'un fichier terminé ou d'un fichier en cours d'écriture.

Une limite est assumée : le modèle de vision reconnaît une tasse, une bouteille ou un verre, pas une boisson. Le champ correspondant n'est jamais deviné. Les écarts sont donc calculés en nombre de boissons.

## 5. Architecture Lambda

L'architecture Lambda fait coexister deux chemins : un chemin batch, qui traite l'historique complet, et un chemin streaming, qui traite les nouveautés.

![Architecture de la plateforme](../docs/images/architecture.png)

Ce choix est justifié par la nature des données. L'historique vient de fichiers et doit pouvoir être recalculé si une règle change. Les ventes du jour doivent apparaître en quelques minutes, sans attendre le traitement de la nuit. Une architecture Kappa, entièrement en flux, aurait obligé à conserver tout l'historique dans Kafka.

Le reproche habituel fait à Lambda est le **double code** : deux implémentations qui divergent avec le temps. Ici, les deux chemins appellent les mêmes fonctions Silver et Gold. Seule l'entrée dans Bronze diffère.

### Choix techniques

| Besoin | Outil retenu | Pourquoi | Alternative écartée |
|---|---|---|---|
| Transporter les événements | Kafka | Messages conservés et relisibles après une panne | RabbitMQ : message supprimé après lecture |
| Capturer la caisse | Debezium | Voit aussi les modifications et les suppressions | Requête périodique : suppressions manquées |
| Traiter batch et flux | Spark | Un seul langage pour les deux chemins, SQL et ML inclus | Flink : plus rapide en flux, mais un second outil pour le reste |
| Stocker le lakehouse | Delta Lake | Transactions et `MERGE` | Parquet seul : ni mise à jour ni transaction |
| Contrôler la qualité | Great Expectations | Règles lisibles et rapports HTML | Contrôles écrits à la main, difficiles à suivre |
| Orchestrer | Airflow | Dépendances, reprises et historique des exécutions | Cron : aucune reprise par étape |
| Suivre les modèles | MLflow | Compare les entraînements et garde les modèles | Tableur : pas de lien avec le modèle |
| Restituer | Streamlit | Écrit en Python, sans licence | Power BI : licence et poste Windows |

### Avantages, limites et risques

| | Constat | Réponse dans le projet |
|---|---|---|
| Avantage | L'historique est recalculable et les nouveautés arrivent vite | Deux entrées, une seule couche Gold |
| Avantage | Une panne du flux ne bloque pas l'analyse de l'historique | Le batch et le streaming s'exécutent séparément |
| Limite | Plus de composants à exploiter qu'une solution simple | Profils Docker : on ne démarre que le nécessaire |
| Limite | Une donnée peut passer par les deux chemins | Réconciliation par clé métier, testée |
| Risque | Deux traitements écrivent en même temps | Verrou unique sur le lakehouse |
| Risque | Le journal PostgreSQL grossit si Debezium est arrêté | Taille conservée plafonnée, à surveiller en production |

### Réconciliation des deux chemins

Les deux derniers jours de caisse et le dernier jour de caméra passent volontairement par les deux chemins, pour prouver que rien n'est compté deux fois. La fusion suit trois règles :

1. une clé métier compte une seule fois ;
2. la version la plus récente gagne, selon l'horodatage puis la position dans le journal PostgreSQL ;
3. l'origine (`batch`, `stream` ou `both`) est conservée pour le contrôle.

Le recouvrement mesuré est le suivant :

| Fait | Origine | Lignes |
| --- | --- | ---: |
| Services | batch | 25 376 |
| Services | both | 609 |
| Services | stream | 287 |
| Lignes de vente | batch | 22 914 |
| Lignes de vente | both | 1 049 |
| Lignes de vente | stream | 256 |

## 6. Kafka et Debezium

### Capture des changements

L'application de caisse écrit dans PostgreSQL et ignore tout de Kafka. Debezium lit le journal des transactions et publie chaque création (`c`), modification (`u`) et suppression (`d`), ainsi que l'état initial (`r`). Cette méthode a deux avantages sur une interrogation régulière : aucune modification de la caisse, et aucune suppression manquée.

La table est configurée avec `REPLICA IDENTITY FULL` : lors d'une suppression, le message contient l'ancienne ligne, ce qui permet de savoir quelle journée recalculer.

### Topics

| Topic | Contenu | Clé |
|---|---|---|
| cafevision.camera.events | Événements caméra valides | Café |
| cafevision.pos.transactions | Changements des tickets | Ticket |
| cafevision.pos.transaction_items | Changements des lignes | Ligne |
| cafevision.services | Services validés par Silver | Événement |
| cafevision.anomalies | Nouvelles anomalies | Anomalie |
| cafevision.dead-letter | Messages rejetés et motifs | Événement |

Kafka fonctionne en mode KRaft, sans ZooKeeper. Le producteur est idempotent et attend l'accusé de réception. Un événement mal formé n'est pas perdu : il part dans la dead-letter queue avec son motif.

### Vérification

Un test insère une vente dans PostgreSQL, la modifie, la supprime, puis lit Kafka. Il vérifie que les trois opérations arrivent dans l'ordre, avec des positions croissantes dans le journal.

## 7. Lakehouse et architecture Médaillon

Le lakehouse repose sur Delta Lake, qui ajoute aux fichiers Parquet des transactions, un historique de versions et l'instruction `MERGE`.

| Couche | Rôle | Mécanisme principal |
|---|---|---|
| Bronze | Garder la donnée brute et son origine | Ajout seul, JSON et métadonnées Kafka |
| Silver | Fournir une donnée fiable | Contrôle, typage, `MERGE` par clé et par chemin |
| Gold | Répondre aux questions métier | Recalcul par journée touchée |

Volumes mesurés :

| Couche | Tables | Lignes | Taille (Mo) |
| --- | ---: | ---: | ---: |
| Bronze | 3 | 68 753 | 7,85 |
| Silver | 6 | 68 303 | 5,92 |
| Gold | 25 | 75 152 | 4,44 |
| Quarantaine | 1 | 248 | 0,08 |

Ces volumes ont été mesurés à la fin de l'exécution Airflow. Le streaming a ensuite reçu 2 029 messages de plus, dont 2 rejetés, ce qui explique les totaux un peu plus élevés de la section suivante.

### Idempotence

Relancer un traitement ne doit rien changer. Côté batch, un registre mémorise les lots déjà intégrés. Côté streaming, Delta reconnaît un micro-lot déjà écrit grâce à son identifiant de transaction. Un test relance le calcul complet et compare les résultats ligne à ligne.

### Retards et corrections

Une donnée tardive rejoint sa journée d'origine, et seules les journées touchées sont recalculées. Un écart reste **provisoire** pendant 120 minutes, le temps de recevoir les facturations tardives, puis devient **confirmé**.

### Fuseau horaire

Les instants sont stockés en UTC et la journée métier est calculée à l'heure de Casablanca, d'après la base internationale des fuseaux. Ce point a été important : le Maroc est revenu à UTC+0 le 20 septembre 2026. Nos premiers tests supposaient UTC+1 et échouaient, alors que la plateforme calculait la bonne heure. Un test couvre maintenant les deux périodes.

## 8. Qualité des données

Great Expectations mesure chaque règle sur les données brutes : 13 règles pour les événements caméra, 14 pour les tickets, 13 pour les lignes. Elles portent sur la présence des champs, les valeurs autorisées, les bornes, les références vers les cafés et les produits, la cohérence des montants et la plausibilité des dates.

Chaque règle a une sévérité :

- **critique** : la ligne part en quarantaine, avec la liste des règles non respectées ;
- **avertissement** : l'écart est mesuré et affiché, la ligne est conservée. C'est le cas des doublons, qui sont éliminés ensuite.

| Chemin | Lignes reçues | Acceptées | Rejetées | Doublons écartés |
| --- | ---: | ---: | ---: | ---: |
| batch | 66 414 | 66 167 | 247 | 341 |
| stream | 4 368 | 4 365 | 3 | 644 |

Sur 70 782 lignes contrôlées, 99,65 % sont conformes, 250 ont été mises en quarantaine et 985 doublons ont été écartés. Ces défauts ont été introduits volontairement par le générateur ; le contrôle les retrouve.

![Page Qualité des données](../docs/images/captures/qualite.png)<!--13-->

## 9. Modélisation de l'entrepôt

L'entrepôt suit une modélisation en étoile. Cinq tables de faits partagent les mêmes dimensions, ce qui forme une constellation.

![Schéma relationnel de l'entrepôt](../docs/images/schema_entrepot.png)

| Table de faits | Grain : une ligne par |
|---|---|
| fact_services | Boisson servie observée |
| fact_sales | Ligne de ticket |
| fact_reconciliation | Café et heure |
| fact_anomalies | Anomalie |
| fact_predictions | Café, heure, modèle et type de prévision |

La jointure entre lignes et tickets est de type N-1 : elle ne peut pas multiplier les montants. Des tests contrôlent l'unicité des clés et la présence de chaque référence dans sa dimension.

### Principaux indicateurs

| Indicateur | Formule |
|---|---|
| Chiffre d'affaires net | Ventes après remises, annulations et remboursements |
| Écart | Boissons servies − boissons facturées |
| Taux d'écart | Écart ÷ boissons servies × 100, vide si rien n'a été servi |
| Panier moyen | Chiffre d'affaires ÷ tickets valides |
| Perte potentielle | Écart non expliqué × prix moyen du café ce jour-là |

Exemple de contrôle : 10 boissons servies et 8 facturées à 15 MAD donnent un chiffre d'affaires de 120 MAD, un écart de 2 et un taux de 20 %. Ce scénario est un test automatisé. Il est rejoué avec un doublon, une facturation tardive, une relance et une annulation.

## 10. Cube OLAP

Le cube est calculé par Spark SQL avec `GROUPING SETS`, sur trois hiérarchies :

- temps : total, année, mois, semaine, jour, heure ;
- géographie : total, ville, café ;
- produit : total, catégorie, produit.

Cela représente 54 regroupements. Les instructions `CUBE` et `ROLLUP` sont aussi utilisées dans deux tables complémentaires.

| Opération | Exemple du projet | Requête |
|---|---|---|
| Slice | Ventes de Casablanca uniquement | q09 |
| Dice | Deux villes, catégorie Café, le matin | q10 |
| Drill-down | Année, puis mois, puis jour | q11 |
| Roll-up | Produit, puis catégorie, puis total | q12 |
| Pivot | Catégories en lignes, jours en colonnes | q13 |

Les 17 requêtes métier sont documentées dans `warehouse/sql/business_queries.sql` et exécutées par les tests. Un autre test vérifie que chaque niveau du cube se ré-additionne exactement au total général.

![Exploration du cube dans le dashboard](../docs/images/captures/olap.png)<!--13-->

## 11. Machine learning et variables

### Objectif

Prévoir, pour chaque café, le nombre de boissons servies pendant la prochaine heure d'ouverture.

### Variables

| Famille | Variables |
|---|---|
| Calendrier | Heure, jour, mois, week-end, heure et jour encodés en sinus et cosinus |
| Retards | Services à h−1, h−24 et h−168 ; ventes à h−1 et h−24 |
| Moyennes mobiles | 3 heures et 24 heures précédentes |
| Historique | Moyenne passée du café, et moyenne passée du café à cette heure |
| Établissement | Identifiant du café |

Toutes ces variables sont connues **avant** l'heure à prévoir. Un test modifie artificiellement le futur et vérifie qu'aucune variable du passé ne change : il n'y a pas de fuite temporelle.

### Absence de données et zéro

Trois heures d'ouverture consécutives sans aucun événement signalent une panne de collecte, pas une demande nulle. Ces heures sont exclues de l'apprentissage. Une heure isolée sans service reste un vrai zéro.

### Protocole

Les données sont séparées dans l'ordre du temps : 70 % entraînement, 15 % validation, 15 % test. Deux configurations de Random Forest et un modèle Gradient Boosted Trees sont entraînés. La configuration est choisie sur la validation, réentraînée sur entraînement et validation, puis évaluée **une seule fois** sur le test.

## 12. Évaluation

Le test porte sur 248 heures, du 13/12/2026 au 18/12/2026.

| Modèle (jeu de test) | MAE | RMSE | R² | RMSE validation |
| --- | ---: | ---: | ---: | ---: |
| Gradient Boosted Trees | 3,69 | 4,71 | 0,523 | 5,74 |
| **Random Forest** (retenu) | 3,63 | 4,75 | 0,515 | 5,50 |
| Référence : moyenne historique | 3,72 | 4,94 | 0,476 | 5,58 |
| Référence : semaine précédente | 5,71 | 7,35 | -0,161 | 7,12 |

Le modèle retenu est **Random Forest**, avec une erreur absolue moyenne de 3,63 boissons par heure. Sa RMSE est inférieure de 3,8 % à celle de la meilleure référence, la moyenne historique. Sur ce même test, Gradient Boosted Trees obtient une RMSE de 4,71, contre 4,75 pour le modèle retenu. Le choix reste fondé sur la validation : départager les modèles sur le test fausserait la mesure.

Ce gain est réel mais modeste, et il faut le lire honnêtement. La référence est déjà forte, car l'activité simulée est très régulière d'une semaine à l'autre. Les variables les plus utiles sont d'ailleurs la moyenne historique du café à cette heure et la valeur de la semaine précédente. Avec un R² de 0,515, une partie importante des variations reste imprévisible : elle vient du bruit introduit par le générateur.

![Prévisions : valeurs réelles et prévues](../docs/images/captures/previsions.png)<!--12.5-->

Ces scores valident la chaîne technique. Ils ne permettent pas de prédire la performance dans un vrai café.

## 13. Orchestration avec Airflow

Le DAG `cafevision_end_to_end_pipeline` enchaîne 18 étapes : vérification des services, génération, sources, ingestion, Bronze, qualité, Silver, flux borné, réconciliation, Gold, cube, variables, entraînement, évaluation, prévisions, publication, métriques, rapport.

![DAG complet dans Airflow](../docs/images/captures/airflow.png)

| Étape | Statut | Durée (s) | Lignes |
| --- | --- | ---: | ---: |
| check | réussie | 0 |  |
| generate | réussie | 4 | 92 715 |
| sources | réussie | 1 |  |
| load_pos | réussie | 4 | 645 |
| bronze | réussie | 186 | 66 414 |
| quality | réussie | 643 | 66 414 |
| silver | réussie | 538 | 66 167 |
| stream_once | réussie | 337 |  |
| reconcile | réussie | 90 |  |
| gold | réussie | 257 |  |
| cube | réussie | 179 | 7 239 |
| features | réussie | 168 | 3 096 |
| train | réussie | 271 |  |
| evaluate | réussie | 83 |  |
| predict | réussie | 139 | 998 |
| publish | réussie | 61 | 25 |
| metrics | réussie | 80 | 212 456 |
| report | réussie | 0 |  |

Chaque étape est un processus indépendant, avec un délai maximal et une reprise automatique. Le flux continu ne bloque jamais le DAG : l'étape de streaming traite les messages en attente puis s'arrête.

L'exécution complète de référence a réussi 18 étapes, pour 51 minutes de traitement cumulé. Interrompue le 19 décembre pendant l'entraînement par l'arrêt du poste, elle a repris le 22 décembre à cette étape, sans recalculer les 12 précédentes. Un second DAG contrôle toute la couche Bronze et échoue si la conformité passe sous 95 %.

## 14. Suivi des modèles avec MLflow

L'expérience `CafeVision_Demand_Forecasting` enregistre pour chaque modèle les hyperparamètres, les métriques de validation et de test, la durée, la version des données, l'importance des variables et le modèle lui-même. Les références simples y figurent aussi, pour que la comparaison reste visible.

![Exécutions comparées dans MLflow](../docs/images/captures/mlflow.png)<!--12-->

Les métadonnées sont dans PostgreSQL et les modèles dans un volume Docker : ils survivent à l'arrêt des conteneurs.

## 15. Dashboard

Le dashboard Streamlit comporte huit pages : vue d'ensemble, suivi en temps réel, analyse commerciale, réconciliation, prévisions, exploration OLAP, qualité et administration.

![Page Vue d'ensemble](../docs/images/captures/vue_ensemble.png)<!--12.5-->

Règles suivies :

- aucune valeur n'est écrite dans le code : tout vient de PostgreSQL, avec un compte en lecture seule ;
- si une table manque, la page l'explique et donne la commande à lancer ;
- la couleur d'un café ne change pas selon les filtres, et la palette reste lisible en cas de daltonisme ;
- chaque tableau peut être filtré et exporté en CSV.

## 16. Supervision avec Grafana

Grafana lit le schéma `monitoring`, alimenté par les traitements eux-mêmes. Le tableau de bord est créé automatiquement au démarrage et contient 13 panneaux : événements reçus et acceptés, taux de rejet, doublons, erreurs, fraîcheur, débit, latence, durée des étapes, volumes par couche, durée d'entraînement, dernier statut et conformité.

![Supervision dans Grafana](../docs/images/captures/grafana.png)

Trois alertes sont évaluées chaque minute : étape en erreur, taux de rejet supérieur à 5 %, données non actualisées depuis 24 heures. Pendant le développement, la première s'est déclenchée sur une erreur réelle de l'étape de métriques, corrigée ensuite.

## 17. Gouvernance, sécurité et RGPD

### Gouvernance et sécurité

- **Catalogue et dictionnaire** : chaque colonne est décrite. Le dictionnaire est généré à partir des schémas réels, il ne peut donc pas être en retard sur le code.
- **Lignage** : chaque ligne Silver permet de retrouver le message d'origine et sa position dans Kafka.
- **Accès** : sept comptes PostgreSQL distincts, limités à leur usage. Un test vérifie que le compte du dashboard ne peut ni écrire ni supprimer.
- **Secrets** : générés aléatoirement à l'installation, stockés dans un fichier exclu de Git.
- **Réseau** : tous les ports sont limités à la machine locale.

### Données personnelles : ce que la plateforme traite

Le RGPD s'applique à toute information qui se rapporte à une personne identifiée ou identifiable. Nous avons donc examiné chaque donnée stockée, et pas seulement les images.

| Donnée | Donnée personnelle ? | Traitement dans le projet |
|---|---|---|
| Images et vidéos du comptoir | Oui, si une personne est reconnaissable | Jamais reçues : elles restent dans CaféVision |
| Événement de service (objet, heure, caméra, confiance) | Pas directement | Conservé dans Bronze, Silver et Gold |
| Identifiant de suivi `track_id` | Non : il désigne un contenant pendant une session | Aucun lien avec une personne |
| Ticket de caisse | Non : la base ne contient ni client ni employé | Montant, statut, produits |
| Moyen de paiement | Non : espèces, carte ou mobile | Aucun numéro de carte |

Un risque indirect demeure. Dans un petit café où une seule personne travaille à une heure donnée, un écart horaire croisé avec le planning pourrait la désigner. C'est pourquoi les indicateurs sont produits par café et par heure, jamais par employé, et le planning n'est pas intégré.

### Application des principes du RGPD

| Principe | Mesure appliquée | Reste à faire en production |
|---|---|---|
| Finalité (art. 5) | Mesurer l'activité et repérer des écarts à vérifier | Écrire la finalité avec le gérant et interdire tout usage disciplinaire |
| Minimisation (art. 5) | Seul l'événement de comptage est transmis | Cadrer la caméra sur le comptoir |
| Exactitude (art. 5) | Contrôles Great Expectations, quarantaine, corrections de caisse reprises | Mesurer l'erreur de détection dans un vrai café |
| Conservation limitée (art. 5) | Purge des données : Bronze 400 jours, quarantaine 90 jours, supervision 180 jours | Planifier la purge et l'étendre à Silver et Gold |
| Décision automatisée (art. 22) | Aucune : un écart est toujours examiné par une personne | Former les gérants à lire les écarts |
| Protection dès la conception (art. 25) | Ni image, ni nom, ni employé dans le modèle de données | Refaire cet examen à chaque nouvelle source |
| Sécurité (art. 32) | Comptes séparés, lecture seule pour le dashboard, ports locaux, secrets hors de Git | Chiffrement, authentification de Kafka, MLflow et du dashboard, sauvegardes |

### Obligations avant un usage réel

Le projet se situe au Maroc : la **loi n° 09-08** s'applique en premier, sous le contrôle de la **CNDP**. Le RGPD s'y ajoute si l'exploitant est établi dans l'Union européenne ou s'il cible ou suit des personnes qui s'y trouvent.

1. Effectuer les formalités auprès de la CNDP avant d'installer la caméra. La délibération n° 350-2013 encadre la vidéosurveillance dans les lieux de travail ; la durée de conservation des images doit être vérifiée dans ce texte.
2. Informer les clients par une affiche et les salariés par écrit : finalité, responsable, durée, droits.
3. Prévoir un contact pour les demandes d'accès, de rectification et d'opposition.
4. Tenir un registre des traitements (art. 30). Une première version figure dans `governance/rgpd.md`.
5. Réaliser une analyse d'impact (art. 35) si le système est étendu à de nombreux cafés, car il filme un lieu ouvert au public.
6. Prévoir la notification d'une violation de données sous 72 heures lorsque le RGPD s'applique (art. 33).

Le prototype n'utilise que des données synthétiques. Il applique ces principes dès la conception, mais il n'a pas été audité et ne revendique aucune conformité certifiée.

## 18. Tests et résultats

| Suite | Total | Réussis | Échoués | Ignorés | Durée |
| --- | ---: | ---: | ---: | ---: | ---: |
| Unitaires | 40 | 40 | 0 | 0 | 45 min |
| Intégration | 22 | 22 | 0 | 0 | 3 min |

Les tests unitaires s'exécutent sans service, sur un lakehouse temporaire. Les tests d'intégration utilisent les services réels. Le plus complet insère une vente dans PostgreSQL, attend son arrivée dans Gold, l'annule, vérifie que le chiffre d'affaires baisse du même montant, puis la supprime.

### Résultats métier du jeu de démonstration

| Indicateur | Valeur |
|---|---:|
| Boissons servies | 26 272 |
| Boissons facturées | 24 979 |
| Taux d'écart, heures comparables | 5,09 % |
| Chiffre d'affaires net | 371 531 MAD |
| Panier moyen | 25,80 MAD |
| Anomalies à vérifier | 145 |

Le taux d'écart porte sur les heures où la caméra fonctionnait, soit 1 336 boissons d'écart. La simple différence entre les deux totaux donne 1 293, car elle inclut aussi les heures de panne de caméra.

### Erreurs trouvées grâce aux tests et aux exécutions réelles

| Problème | Correction |
|---|---|
| Deux tables de même nom dans Bronze et Silver bloquaient l'enregistrement des volumes | Couche ajoutée à la clé |
| Tickets simulés quelques secondes avant l'ouverture, d'où de fausses pannes de caméra | Heure de commande bornée à l'ouverture |
| Décalage horaire supposé fixe dans les tests | Utilisation de la base des fuseaux |
| Horodatages publiés sans fuseau | Type `timestamptz` |
| Le service de streaming continu ne démarrait pas : une expression Spark était créée avant la session | Expression placée dans une fonction, test de démarrage ajouté |

### Performances

Le streaming a traité 6 micro-lots, d'une durée médiane de 107 secondes. Sur ce portable, le temps est dominé par les validations Delta et la planification de Spark, pas par le volume. Pendant la démonstration filmée, un écart provoqué est apparu dans le dashboard en un peu moins de 5 minutes. Trois optimisations ont été apportées : lecture groupée des partitions, écritures parallèles de tables distinctes, et réglages Spark adaptés aux petits lots.

## 19. Limites et perspectives

**Limites**

- Les données sont simulées. Aucun café réel n'a été connecté.
- La plateforme tourne sur une seule machine, sans tolérance à la panne du poste.
- L'historique de 42 jours ne permet pas d'apprendre une saisonnalité annuelle.
- La caméra ne reconnaît pas le produit servi ; la perte financière est donc une estimation.
- Les profils de données volumineux sont prévus mais n'ont pas été exécutés.
- Kafka, MLflow et le dashboard n'ont pas d'authentification : c'est acceptable en local, pas en production.

**Perspectives**

- Expérimenter dans un café pilote, après accord écrit et vérification juridique.
- Exécuter le profil `bigdata` sur un cluster Spark avec un stockage objet.
- Reconnaître le type de boisson pour rapprocher produit par produit.
- Prévoir plusieurs heures à l'avance et intégrer la météo ou les événements locaux.
- Envoyer les alertes au gérant.

## 20. Conclusion

Le projet répond à la question posée : il rapproche deux sources imparfaites et produit des écarts traçables, sans double comptage, avec un statut clair entre provisoire et confirmé.

L'apport principal n'est pas un outil en particulier, mais leur cohérence. Le même code sert au batch et au streaming, chaque indicateur peut être remonté jusqu'au message d'origine, et les règles métier sont vérifiées par des tests.

La suite logique est une expérimentation sur des données réelles. Elle seule permettra de mesurer la valeur de la plateforme pour un gérant.
