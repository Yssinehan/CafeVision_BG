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

## Points à vérifier avant un déploiement au Maroc

- Application de la **loi n° 09-08** relative à la protection des personnes physiques à l'égard du traitement des données à caractère personnel, et formalités auprès de la **CNDP**.
- Règles de la CNDP sur la vidéosurveillance dans les lieux de travail et les lieux ouverts au public : finalité, information des personnes, durée de conservation des images.
- Information des salariés, car les caméras filment une zone de travail même si le système n'identifie personne.
- Durée légale de conservation des pièces comptables.
- **RGPD** (Union européenne) si des personnes situées dans l'Union sont concernées ou si les données y sont hébergées.

## Avant tout passage en réel

1. Décrire le traitement et sa finalité avec le responsable de l'établissement.
2. Cadrer les caméras sur le comptoir, sans zone de repos ni poste individuel.
3. Vérifier qu'un croisement d'horaires ne permet pas de suivre indirectement un employé. Les indicateurs sont donc produits par café et par heure, jamais par personne.
