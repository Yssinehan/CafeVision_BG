# Sécurité

## Secrets

- Tous les mots de passe sont dans `.env`, ignoré par Git. `.env.example` ne contient que des valeurs `CHANGE_ME`.
- `scripts/setup.ps1` génère des mots de passe aléatoires de 144 bits à la première installation.
- Le conteneur du dashboard ne reçoit que le mot de passe de son propre compte et ne monte pas `.env`.

## Comptes PostgreSQL

| Compte | Droits | Utilisé par |
|---|---|---|
| `pos_app` | Lecture et écriture dans `pos`, base de caisse seulement | Simulation de caisse |
| `debezium` | Réplication, lecture des deux tables publiées | Kafka Connect |
| `analytics_writer` | Écriture dans `gold`, `dw`, `cube`, `monitoring`, `catalog` | Spark |
| `dashboard_ro` | Lecture seule | Streamlit |
| `grafana_ro` | Lecture seule de `monitoring` | Grafana |
| `mlflow`, `airflow` | Leur propre base uniquement | MLflow, Airflow |

Le compte `postgres` ne sert qu'à l'initialisation. Les restrictions sont vérifiées par `test_roles_are_restricted`.

## Exposition réseau

- Tous les ports sont publiés sur `127.0.0.1` : rien n'est accessible depuis le réseau local.
- Les conteneurs du pipeline et d'Airflow s'exécutent avec un utilisateur non administrateur.

## Entrées non fiables

- Les événements caméra sont contrôlés par un schéma avant publication ; les messages invalides vont dans `cafevision.dead-letter`.
- Les requêtes SQL du dashboard utilisent des paramètres liés. Les valeurs affichées en HTML sont échappées.

## Limites assumées du prototype

| Limite | Mesure à prévoir en production |
|---|---|
| Kafka sans chiffrement ni authentification | TLS, SASL et listes de contrôle d'accès |
| MLflow et dashboard sans connexion utilisateur | Proxy d'authentification, gestion des profils |
| Secrets dans un fichier local | Coffre de secrets, rotation |
| Volumes non chiffrés | Chiffrement du disque et des sauvegardes |
| Pas de sauvegarde automatique | Sauvegarde PostgreSQL et copie du lakehouse |
