# Protection des données personnelles

> Ce document décrit les choix de conception du prototype. Il ne constitue ni un avis juridique ni une certification de conformité. Les points marqués « à vérifier » doivent être validés par une personne compétente avant tout usage réel.

## Données traitées

| Donnée | Personnelle ? | Traitement |
|---|---|---|
| Images et vidéos | Oui, si une personne est reconnaissable | **Jamais reçues** par la plateforme. Elles restent dans CaféVision. |
| Événements de service (objet, heure, caméra, confiance) | Non en soi | Conservés en Bronze, Silver, Gold |
| Identifiant de suivi (`track_id`) | Non : il désigne un objet, dans une session | Non relié à une personne |
| Tickets de caisse | Non : ni client ni employé dans le modèle | Conservés |
| Moyen de paiement | Non : seulement `cash`, `card` ou `mobile` | Aucun numéro de carte |

Les données livrées avec le projet sont entièrement synthétiques.

## Principes appliqués

- **Minimisation** : seul l'événement de comptage est transmis, pas l'image.
- **Finalité** : mesurer l'activité et vérifier des écarts. Les anomalies ne désignent jamais un employé.
- **Pas de décision automatique** : un écart est un point à vérifier, jamais une preuve de fraude. Chaque anomalie liste des causes possibles.
- **Conservation limitée** : durées réglables, purge par `python -m processing.pipeline retention`.
- **Droits d'accès** : comptes séparés, lecture seule pour la restitution.

## Registre simplifié du traitement

| Rubrique | Contenu |
|---|---|
| Traitement | Rapprochement des boissons servies et facturées, prévision de la demande |
| Responsable | L'exploitant du café (à désigner). Dans le prototype : l'équipe du projet, sur des données synthétiques |
| Finalité | Mesurer l'activité, repérer des écarts à vérifier, préparer stocks et personnel |
| Base légale (RGPD, art. 6) | À déterminer avec l'exploitant ; l'intérêt légitime suppose une mise en balance écrite |
| Personnes concernées | Clients et salariés présents dans le champ de la caméra |
| Données reçues par la plateforme | Événements de comptage et tickets, sans image, nom ni identifiant de personne |
| Destinataires | Gérant et direction (dashboard), équipe technique (Grafana, Airflow) |
| Conservation | Bronze 400 jours, quarantaine 90 jours, supervision 180 jours. Silver et Gold : pas encore de purge |
| Sécurité | Voir [security.md](security.md) |
| Transfert hors du pays | Aucun : tout reste sur la machine locale |

## Analyse des risques

| Risque | Vraisemblance | Mesure en place | Mesure à prévoir |
|---|---|---|---|
| Identifier un employé en croisant un écart et le planning | Moyenne dans un petit café | Résultats par café et par heure, planning non intégré | Seuil minimal d'effectif avant affichage horaire |
| Utiliser un écart comme preuve de faute | Moyenne | Causes possibles affichées, statut « à vérifier » | Règle écrite interdisant l'usage disciplinaire |
| Recevoir des images par erreur | Faible | Schéma d'événement contrôlé, sans champ image | Contrôle à chaque nouvelle source |
| Accès non autorisé aux données | Faible en local, élevée en réseau | Comptes séparés, ports sur `127.0.0.1` | Authentification, chiffrement, journal des accès |
| Garder les données trop longtemps | Moyenne | Commande de purge | Planification et purge de Silver et Gold |

## Droits des personnes

La plateforme ne permet pas de retrouver une personne : une demande d'accès ou d'effacement concerne donc d'abord les images, conservées par le système de caméra. L'exploitant doit indiquer un contact et répondre aux demandes d'accès, de rectification et d'opposition.

## Points à vérifier avant un déploiement au Maroc

- Application de la **loi n° 09-08** relative à la protection des personnes physiques à l'égard du traitement des données à caractère personnel, et formalités auprès de la **CNDP**.
- Règles de la CNDP sur la vidéosurveillance (délibération n° 350-2013) dans les lieux de travail et les lieux ouverts au public : finalité, information des personnes, durée de conservation des images.
- Information des salariés, car les caméras filment une zone de travail même si le système n'identifie personne.
- Durée légale de conservation des pièces comptables.
- **RGPD** (Union européenne) si l'exploitant est établi dans l'Union, ou s'il cible ou suit des personnes qui s'y trouvent.

## Avant tout passage en réel

1. Décrire le traitement et sa finalité avec le responsable de l'établissement.
2. Cadrer les caméras sur le comptoir, sans zone de repos ni poste individuel.
3. Vérifier qu'un croisement d'horaires ne permet pas de suivre indirectement un employé. Les indicateurs sont donc produits par café et par heure, jamais par personne.
