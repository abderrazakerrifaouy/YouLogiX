# YouLogiX · Conception de la base de données

[Guide LLD](LLD.md) · [Source PlantUML](erd.puml) · [Référence PostgreSQL](schema.sql)

Le colis porte le statut courant, pour que le livreur et le client puissent le consulter directement. Une seconde table conserve le parcours complet. Chaque changement réel produit aussi une notification interne pour l’expéditeur. Les six tables du brief sont ainsi complétées par une septième table liée à FR-14.

![Modèle relationnel et cardinalités](apercus/erd.png)

## 1. Dictionnaire de données

Les noms SQL sont en anglais et en `snake_case`. Chaque table possède une clé primaire `id bigint GENERATED ALWAYS AS IDENTITY`. Les clés étrangères ont le même type. Tous les champs sont obligatoires sauf ceux marqués **facultatif**. Les dates utilisent `timestamptz` et sont sérialisées en UTC. Les longueurs et les valeurs par défaut constituent des propositions de conception.

### Référentiels

| Table | Colonnes hors clé primaire | Décision |
|---|---|---|
| `senders` | `last_name` et `first_name` varchar(80), `phone` varchar(24), `address` varchar(250), `email` varchar(254) facultatif | Expéditeur propriétaire de l’envoi et des notifications. |
| `recipients` | Mêmes cinq colonnes que `senders` | Destinataire de l’envoi. Une adresse e-mail commune ne prouve pas que deux fiches représentent la même personne. |
| `zones` | `name` varchar(100), `postal_code` varchar(12) | Couple unique après nettoyage. Conserver les zéros initiaux. |
| `drivers` | `last_name` et `first_name` varchar(80), `phone` varchar(24), `vehicle` varchar(100), `zone_id` FK | Une zone par livreur. Un changement de zone incompatible avec une livraison en cours est refusé. |

Le schéma Pydantic enlève les espaces en bordure et contrôle le format de l’e-mail fourni. Un téléphone est une chaîne. Les coordonnées ne donnent pas de droits d’accès. Toute référence utilisée, y compris par un colis archivé, bloque la suppression physique de la fiche concernée.

### Colis · `parcels`

| Colonne | Type | Règle |
|---|---|---|
| `sender_id`, `recipient_id`, `zone_id` | bigint FK | Un seul expéditeur, un seul destinataire et une seule zone par colis. |
| `driver_id` | bigint FK facultatif | Zéro ou un livreur. Obligatoire à partir de la collecte. |
| `description` | varchar(500) | Texte non vide, recherche partielle. |
| `weight_kg` | numeric(9,3) | De 0,001 à 999 999,999 kg, au plus trois décimales. Borne de stockage, aucune politique commerciale de poids maximal n’est supposée. |
| `destination_city` | varchar(100) | Ville de destination, distincte de la zone. |
| `priority` | varchar(8) | Proposition CL-02 pour permettre le filtrage demandé. Valeurs `low`, `normal` par défaut, `high`. |
| `status` | varchar(16) | Initialement `created`. Le service dédié contrôle chaque transition. |
| `created_at` | timestamptz | Date de création, fournie par PostgreSQL. |
| `archived_at` | timestamptz facultatif | Null pour un colis visible. Archivage proposé uniquement si le colis est créé et sans affectation. |

### Historique · `status_history`

| Colonne | Type | Règle |
|---|---|---|
| `parcel_id` | bigint FK | Colis concerné. |
| `old_status` | varchar(16) facultatif | Null uniquement pour l’événement initial. |
| `new_status` | varchar(16) | Nouvelle étape, unique par colis dans le cycle strict proposé. |
| `changed_at` | timestamptz | Heure de l’événement. L’ordre de lecture est `changed_at ASC, id ASC`. |
| `driver_id` | bigint FK facultatif | Null à la création sans affectation. Conserver le livreur effectif de chaque passage. |

### Notifications · `notifications`

| Colonne | Type | Règle |
|---|---|---|
| `history_id` | bigint unique | Un événement a au plus une notification. La création initiale n’en a aucune. |
| `parcel_id`, `sender_id` | bigint | Deux FK composées vérifient que l’événement concerne ce colis et que l’expéditeur en est le propriétaire. |
| `message` | varchar(250) | Exemple « Le colis 42 est en transit. » |
| `created_at` | timestamptz | Date d’émission. |
| `read_at` | timestamptz facultatif | Null signifie non lue. Le premier marquage conserve son horodatage. |

Les contraintes uniques `parcels(id, sender_id)` et `status_history(id, parcel_id)` servent de cibles aux deux FK. Le champ `sender_id` de la notification ne peut donc pas désigner un autre expéditeur. Le rattachement au colis sert aussi à filtrer sans exposer d’informations sur le destinataire.

## 2. Exemple complet · colis 42

Hypothèses BR-18 et BR-21 retenues pour l’exemple. L’affectation au livreur 7 a lieu entre les deux premières lignes. Cette affectation ne crée aucun changement de statut.

| Ancien statut | Nouveau statut | Livreur | Historique cumulé | Notifications cumulées |
|---|---|---:|---:|---:|
| null | `created` | — | 1 | 0 |
| `created` | `collected` | 7 | 2 | 1 |
| `collected` | `in_stock` | 7 | 3 | 2 |
| `in_stock` | `in_transit` | 7 | 4 | 3 |
| `in_transit` | `delivered` | 7 | 5 | 4 |

Le service conserve cet historique en lecture seule pour les utilisateurs. Si un retour ou un échec de livraison devient nécessaire, revoir la contrainte unique par étape, la table des transitions, la taille maximale de l’historique et les scénarios de test avant migration.

## 3. Frontière entre SQL et le service

| PostgreSQL garantit | Le service garantit dans une transaction |
|---|---|
| Références existantes, poids positif fini, domaines et couples de statuts autorisés | Visibilité par acteur, livreur courant, compatibilité de zone, contrôle du statut précédent réel |
| Au plus une occurrence de chaque étape par colis et une notification par événement | Création obligatoire de la première ligne puis une notification pour chaque transition effective seulement |
| Archives limitées aux colis créés sans livreur | Exclusion des archives de toutes les opérations ordinaires, lecture détaillée réservée au gestionnaire selon US-23 |

Les contraintes SQL seules ne synchronisent pas les trois tables. L’application effectue les écritures dans une transaction commune. Ne pas ajouter de déclencheur qui dupliquerait ces écritures. Restreindre le compte applicatif pour éviter les suppressions directes du journal.

## 4. Accès et index

- Les listes par expéditeur, destinataire, livreur et zone utilisent des index composés avec `id`. Le filtre sur le statut actif dispose d’un index partiel.
- L’historique d’un colis et les notifications d’un expéditeur ont des index dédiés. La liste non lue bénéficie d’un index partiel sur `read_at IS NULL`.
- Appliquer les filtres de propriété avant le comptage et la pagination. Utiliser `ILIKE` avec valeur paramétrée et caractères de motif échappés pour la description. Vérifier le plan sur des données représentatives avant d’ajouter un index trigramme, de ville ou de priorité.

## 5. Migration et contrôle

1. Importer les sept modèles dans les métadonnées utilisées par Alembic. Créer les référentiels, les colis, le journal, puis les notifications.
2. Générer la révision initiale, relire les contraintes composées, les conditions de nullité, les index partiels et les valeurs serveur. Comparer au [SQL de référence](schema.sql).
3. Sur une base de test vierge, appliquer `alembic upgrade head`, tester le parcours, puis tester le retour en arrière et la réinstallation sur une base jetable. Supprimer les tables dans l’ordre inverse des dépendances.
4. Utiliser soit les migrations de l’application, soit le SQL de référence sur une base vide dédiée au contrôle du modèle. Les deux créent les mêmes tables.

Le choix d’authentification CL-01 reste ouvert. Ce schéma ne réserve aucune table de comptes. La correspondance entre identité vérifiée et fiche métier doit être fournie par une source de confiance. Le modèle de support ne conserve aucune conversation dans cette base.
