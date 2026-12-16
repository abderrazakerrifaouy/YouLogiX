# YouLogiX · Étape 04 — Conception détaillée

**YouExpress · Version de travail du 16 décembre 2026 · Backend FastAPI**

Le parcours à démontrer commence par un colis créé et se termine par sa remise au destinataire. Le résultat attendu est **un colis livré, cinq événements d’historique et quatre notifications internes**. Le livreur doit pouvoir répéter la dernière requête sans doubler les événements. Le support général reste disponible par une API de modèle déjà déployé.

## 1. Guide de lecture

Extraire le dossier `docs/system_design/lld/` à la racine du projet. Les documents et les aperçus se consultent hors ligne.

| Question | Document | Aperçu |
|---|---|---|
| Quelles données conserver ? | [Conception des données](database_design.md) et [SQL de référence](schema.sql) | [Relations](apercus/erd.png) · [PlantUML](erd.puml) |
| Qui porte chaque responsabilité ? | [Diagrammes de classes](class_diagram.puml) | [Services](apercus/class_diagram.png) · [Domaine](apercus/class_diagram_001.png) |
| Quand le statut change-t-il ? | [Diagramme d’états](state_diagram.puml) | [Cycle nominal](apercus/state_diagram.png) |
| Comment se déroule une requête ? | [Cinq diagrammes de séquence](sequence_diagram.puml) | [Création](apercus/sequence_diagram.png) · [Affectation](apercus/sequence_diagram_001.png) · [Transition](apercus/sequence_diagram_002.png) · [Suivi](apercus/sequence_diagram_003.png) · [Chatbot](apercus/sequence_diagram_004.png) |
| Quel contrat implémenter ? | [Guide REST](api_design.md) | [OpenAPI JSON](openapi.json) |

**Base d’analyse.** Brief YouLogiX, SRS, 23 User Stories, 33 règles métier, 106 critères d’acceptation, cas d’utilisation, HLD et diagramme d’architecture. La conception se fonde sur les documents fournis. Elle ne présume pas l’existence d’une API déjà développée.

## 2. Arbitrages entre les documents

Le brief impose le monolithe modulaire, les six entités principales, l’historisation automatique et le chatbot par HTTPX. Le canal interne REST des notifications a été retenu pendant l’analyse. Les autres paramètres ci-dessous sont des hypothèses pour produire un contrat cohérent. Ils restent à confirmer.

| Point | Constat et choix de travail | Conséquence |
|---|---|---|
| CL-01 | Quatre profils métier sont décrits sans gestion des comptes. Proposer une identité vérifiée par dépendance et un rôle associé à une fiche. | Ne pas accepter un identifiant fourni dans le corps comme preuve d’identité. Fournisseur d’identité à choisir avant tout usage avec de vraies données. |
| CL-02 | Le filtre de priorité figure dans le brief sans colonne correspondante. | Ajouter `priority`, défaut `normal`, autres valeurs `low` et `high`. |
| CL-03 | La suppression et l’historique complet doivent coexister. | Archiver seulement le colis créé non affecté. Bloquer la suppression des fiches référencées. |
| CL-04 | Les cinq étapes sont connues. Les exceptions ne sont pas décrites. | Avancer d’une seule étape à la fois. Même statut sans effet. Aucun retour, aucune annulation implicite. |
| CL-05 | Le champ livreur est unique. Les transferts interurbains ne sont pas détaillés. | Même zone, réaffectation et retrait avant collecte. Ce modèle ne couvre pas une relève de livreur en transit. |
| CL-06 | Aucun numéro de suivi séparé n’est défini. | Rechercher par identifiant ou description. L’identifiant seul ne donne aucun droit. |
| CL-07 | L’évaluation porte sur l’API et Swagger. | Démonstration par `/docs` et client REST. Aucune interface sur mesure supposée. |
| CL-08 | Le support répond au sujet du service, des étapes et des démarches. | Le modèle ne lit aucune fiche privée. Le suivi individuel emprunte le chemin autorisé. |
| CL-09 | Le gestionnaire organise les tournées et le stock. | Vue par affectation et filtre `in_stock`, sans nouvelle table de tournée ou d’entrepôt. |
| US-23 | L’écriture automatique du journal est exigée. L’accès détaillé est proposé. | Consultation du journal complet pour le gestionnaire, y compris après archivage. Les clients reçoivent une projection limitée. |

## 3. Organisation proposée

Un processus FastAPI, une base PostgreSQL et des appels Python entre modules. Pour minimiser les variations de code, utiliser des routes synchrones `def` et une `Session` SQLAlchemy 2 synchrone pour les requêtes de données. Le chatbot emploie une route `async def` et un `httpx.AsyncClient` partagé pendant la durée de vie de l’application. Aucun verrou de colis n’est gardé pendant un appel réseau.

| Emplacement | Contenu |
|---|---|
| `app/main.py` | Construire l’application, déclarer le cycle de vie HTTPX, les routers et les handlers globaux. |
| `app/core/` | `config.py`, `database.py`, `dependencies.py`, `errors.py`, `handlers.py`, `logging.py`, `pagination.py`. |
| `app/modules/` | `senders`, `recipients`, `drivers`, `zones`, `parcels`, `tracking`, `notifications`, `chatbot`. |
| Chaque module persistant | `router.py`, `schema.py`, `service.py`, `repository.py`, `model.py`, `mapper.py` et `__init__.py`. |
| `parcels/policy.py` | Table des transitions et vérifications métier isolées, testables sans base. |
| `chatbot/` | Router, schémas, service, `client.py` et mapper de réponse du fournisseur. La persistance des conversations n’est pas requise. |
| `alembic/versions/`, `tests/` | Migrations versionnées, tests unitaires des règles, tests PostgreSQL et API. |

### Répartition des responsabilités

1. Le **router** définit la route, le statut de succès, les modèles Pydantic et les dépendances `Depends()`. Les schémas interdisent les champs supplémentaires et rejettent les valeurs invalides.
2. Le **service** décide des droits et des transitions, pilote une seule transaction et construit les données de sortie. Il reçoit les repositories nécessaires par injection.
3. Les **repositories** lisent et écrivent les données avec des paramètres typés. Ils appliquent les filtres transmis par le service. Ils ne choisissent ni les droits ni la transition et ne font aucun commit autonome.
4. Le **mapper** explicite transforme les modèles SQLAlchemy en schémas Pydantic. Par exemple, `to_tracking` extrait les étapes autorisées sans révéler le téléphone du livreur.
5. Les **handlers** traduisent les exceptions métier et les erreurs de validation dans le contrat commun. Les services ne lèvent pas d’exception HTTP.

Une dépendance ouvre la session et la ferme à la fin de la requête. Les repositories partagent la même instance. Pour éviter une transaction déjà commencée, la dépendance d’identité vérifie le jeton sans interroger cette session avant `session.begin()`. Si une résolution SQL du profil est nécessaire, la déplacer dans la transaction métier.

## 4. Cas central · passage en transit

![Séquence de changement de statut](apercus/sequence_diagram_002.png)

Pseudo-code du service. L’entrée est déjà typée. L’API envoie la réponse seulement après la sortie réussie du contexte transactionnel.

```python
def change_status(self, actor, parcel_id, target):
    require_driver(actor)
    with self.session.begin():
        parcel = self.parcels.lock_by_id(parcel_id)
        ensure_visible_assignment(actor, parcel)
        old = parcel.status
        if old != target:
            self.policy.check(actor, parcel, target)
            parcel.status = target
            event = self.history.append(parcel.id, old, target, actor.profile_id)
            self.session.flush()
            self.notifications.add(for_sender(parcel, event.id))
            self.session.flush()
        result = mapper.to_read(parcel)
    return result
```

- **Deux requêtes identiques** avec le même livreur, pour un colis en stock, demandent `in_transit`. La première verrouille la ligne avec `SELECT ... FOR UPDATE`. La seconde relit la version validée sous `READ COMMITTED`, constate le statut identique et n’écrit rien.
- **Conflit de création** si l’insertion de l’historique échoue, le colis et la nouvelle fiche destinataire éventuelle sont annulés ensemble. Pour une transition, l’échec de la notification annule aussi le changement et l’événement.
- **Affectation et zone** lors d’une affectation, verrouiller la fiche du livreur cible avant le colis. Un changement de zone du livreur prend le même verrou avant de contrôler ses colis actifs. Conserver cet ordre dans les opérations concurrentes. Les erreurs de contrainte attendues deviennent un conflit métier après rollback.
- **Accès** vérifier d’abord rôle, visibilité et archivage, y compris pour une répétition. Une requête hors périmètre ne révèle pas le statut. Pour les listes, appliquer ce périmètre au décompte et aux éléments.
- **Traçabilité** journaliser l’identifiant de requête, l’opération et l’issue après commit. Ne pas écrire les coordonnées, les jetons, les conversations ou les secrets dans les logs.

## 5. Support et configuration

Le chatbot répond aux questions générales par l’API d’un LLM déjà déployé. Il ne prend aucune décision de livraison. Une demande de suivi individuel est orientée vers le suivi protégé. Écarter les informations personnelles avant l’appel, limiter les entrées et filtrer les réponses invalides. Proposer 3 secondes de connexion et 15 secondes de lecture, à ajuster après mesure. Distinguer une réponse invalide, un service indisponible et un délai dépassé.

Configurer `DATABASE_URL`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_CONNECT_TIMEOUT`, `LLM_READ_TIMEOUT` et `LOG_LEVEL` avec pydantic-settings. Prévoir `.env.example` sans secret et exclure `.env` de Git. Les paramètres du fournisseur d’identité dépendront de CL-01.

## 6. Traçabilité et tests à mettre en œuvre

| Exigences | Stories | Règles principales | Test révélateur |
|---|---|---|---|
| FR-01, FR-02, FR-03, FR-04 | US-11, US-12, US-13, US-14 | BR-01, BR-05 à BR-09 | Refuser une zone encore référencée et conserver le zéro initial du code postal. |
| FR-05 | US-01, US-15, US-16, US-18, US-19 | BR-10 à BR-16 | Refuser une demande avec poids nul, puis tester un échec après insertion. |
| FR-06, FR-07 | US-09, US-17 | BR-03, BR-17 à BR-19 | L’ancien livreur perd l’accès dès la réaffectation. |
| FR-08, FR-09, FR-10 | US-02, US-03, US-07, US-10, US-23 | BR-02 à BR-04, BR-20 à BR-24 | Rejouer le cycle complet, un saut de statut, puis deux demandes simultanées. |
| FR-11, FR-12, FR-13 | US-20, US-21, US-22 | BR-25 à BR-27 | Deux pages de 20 et 5 résultats visibles, aucun doublon sur données stables. |
| FR-14 | US-04, US-05, US-10 | BR-28 à BR-30 | Quatre notifications, une marquée lue deux fois, trois non lues. Aucun SMS ni e-mail. |
| FR-15 | US-06, US-08 | BR-31 à BR-33 | Un appel réel au fournisseur et un délai simulé sans interruption des opérations logistiques. |

Les contrôles AC-T01 à AC-T06 et AC-N01 à AC-N12 complètent les scénarios par story. Pour la revue, montrer le chemin Router → Service → Repository, la conversion explicite du résultat, les transactions, les filtres et un handler d’erreur. Pour le suivi Jira, rattacher chaque tâche à la story correspondante et consigner les résultats des tests dans le dépôt.

## 7. Vérifications de cette conception

Le contrat OpenAPI a été validé avec Swagger Parser. Les quatre sources PlantUML ont produit neuf vues. Le schéma a été exécuté sur PostgreSQL embarqué avec PGlite. Dix-sept contrôles ont porté notamment sur les clés, le poids, les passages invalides, la contrainte de notification, le rollback et les compteurs du scénario nominal. Ces contrôles ne valident pas encore FastAPI, les migrations Alembic, les droits réels, la concurrence sur deux connexions ni le modèle distant.
