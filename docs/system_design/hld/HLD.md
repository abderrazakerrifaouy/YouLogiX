# HLD — High-Level Design

## YouLogiX — Plateforme intégrée de gestion logistique

**Version :** 1.0 — proposition de conception à valider  
**Références :** `../../requirements/SRS.md`, `../../functional_design/business_rules.md`, `../../functional_design/user_stories.md` et `../../functional_design/acceptance_criteria.md`.

## 1. Objectif

Définir les composants majeurs, leurs responsabilités, leurs échanges et les frontières du système avant la conception détaillée (LLD). Couvrir FR-01 à FR-15 et NFR-01 à NFR-12 du SRS.

## 2. Architecture globale

Le brief impose un monolithe modulaire, organisé par fonctionnalité, avec une Clean Architecture légère. Une application FastAPI déployable regroupe les modules métier. PostgreSQL assure la persistance ; le chatbot consomme un LLM déjà déployé via HTTP REST. Aucun microservice métier, broker ou cache distribué n'est nécessaire pour le périmètre initial.

```mermaid
flowchart TD
    U[Acteurs / Client REST / Swagger] -->|HTTP REST| A[Application FastAPI]
    A --> M[Modules métier]
    M -->|SQLAlchemy| D[(PostgreSQL)]
    A --> C[Module Chatbot]
    C -->|HTTPX REST| L[LLM externe]
```

Le diagramme détaillé des composants est fourni dans `architecture.puml`.

## 3. Technologies

| Composant | Technologie | Responsabilité |
|---|---|---|
| Backend | Python / FastAPI | API REST et injection Depends() |
| Validation | Pydantic 2 | Validation des entrées et schémas de sortie |
| Persistance | SQLAlchemy 2 / PostgreSQL | Accès relationnel et transactions |
| Migrations | Alembic | Évolution versionnée du schéma |
| Client IA | HTTPX | Consommation de l'API du LLM |
| Configuration | pydantic-settings / .env | Configuration externalisée |
| Documentation | OpenAPI / Swagger | Contrat API et démonstration |
| Logs | logging | Journalisation technique |
| Versionnement / suivi | Git, GitHub, Jira | Code et tâches |

Propositions non imposées : uv pour les dépendances, pytest pour les tests, Docker Compose pour le développement local. Versions exactes et choix sync/async de SQLAlchemy à fixer en LLD ; ne pas bloquer la boucle événementielle avec des accès synchrones dans des routes async.

## 4. Modules et responsabilités

| Module | Responsabilité | Exigences |
|---|---|---|
| senders | Gestion des expéditeurs | FR-01 |
| recipients | Gestion des destinataires | FR-02 |
| drivers | Gestion des livreurs et de leur zone | FR-03 |
| zones | Gestion des zones | FR-04 |
| parcels | CRUD, affectation, transitions, recherche et suivi | FR-05 à FR-08, FR-10 à FR-13 |
| tracking | Enregistrement et lecture de l'historique | FR-09, FR-10 |
| notifications | Création et consultation des notifications internes | FR-14 |
| chatbot | Support général via LLM externe | FR-15 |
| core | Configuration, sessions, exceptions, logs, pagination et dépendances communes | NFR transversales |
| auth (proposé) | Identification, rôles et contrôle d'accès | NFR-03, CL-01 |

La pagination et le tri concernent également les autres listes importantes. Les tournées et le stock sont représentés par l'affectation et le statut, sous réserve de validation de CL-09.

## 5. Architecture interne

Chaque module métier persistant contient des routes, schémas Pydantic, modèles SQLAlchemy, repository, service et mapper explicite.

- Router : interface HTTP, validation et injection de dépendances ; aucune règle métier.
- Service : règles métier, autorisation sur les ressources, orchestration et transactions.
- Repository : accès aux données, sans règle métier ni commit indépendant.
- Mapper : conversion explicite du modèle ORM vers le schéma Pydantic.
- Model : représentation persistante ; Schema : contrat d'entrée/sortie.

Le chatbot n'a pas besoin de repository ou de modèle SQLAlchemy en l'absence de persistance des conversations ; il utilise un client HTTP dédié. Les modules communiquent par appels Python à leurs interfaces de service ou de persistance dédiées, sans appels HTTP internes ni dépendances circulaires.

## 6. Flux principaux

### Création d'un colis

Client REST → Router colis → Service colis → vérification des références et droits → insertion du colis et de son historique initial → commit unique → mapping → réponse HTTP. Aucune notification initiale selon BR-28.

### Transition de statut

Le service colis vérifie le propriétaire de l'affectation, les droits et la transition. Il orchestre dans une même transaction la mise à jour du colis, l'insertion de l'historique et la notification de l'expéditeur. En cas d'échec, rollback global. Une stratégie de concurrence (verrouillage ou version optimiste) sera détaillée en LLD pour éviter les doublons. Les répétitions sans changement ne produisent aucun événement supplémentaire selon BR-21.

### Consultation des notifications

L'expéditeur interroge l'API REST pour ses notifications, filtre les non lues et marque une notification comme lue. Aucun SMS, e-mail, WebSocket ni push n'est requis. Les données sont persistées dans PostgreSQL.

### Chatbot

Client → Router chatbot → Service chatbot → Client HTTPX → LLM externe → validation de la réponse → Client. Le chatbot proposé répond aux questions générales, sans accès direct aux colis ni transmission des données personnelles de la plateforme. Il oriente vers le suivi pour les statuts réels. Timeout borné, traitement des erreurs réseau et réponse invalide ; indisponibilité du chatbot sans bloquer les opérations logistiques. Fournisseur, modèle, contrat REST et délais exacts à définir.

## 7. Données et intégrité

Une base PostgreSQL partagée contient les entités expéditeur, destinataire, livreur, zone, colis, historique de statut et notification. Les éventuelles entités de compte dépendent de CL-01. Les clés étrangères, contraintes, index et cardinalités détaillées seront spécifiés en LLD. Les migrations Alembic sont versionnées. L'historique métier est distinct des logs techniques. L'archivage logique proposé préserve les historiques.

## 8. Sécurité

- Identification fiable côté serveur et contrôle par rôle et propriété (proposition CL-01 : jeton, mécanisme exact à valider).
- Vérification des droits sur chaque ressource ; ne pas faire confiance à un identifiant utilisateur fourni par le client.
- Validation Pydantic des entrées ; requêtes paramétrées via SQLAlchemy.
- Secrets dans l'environnement, `.env.example` sans valeurs sensibles ; HTTPS en environnement exposé.
- Ne pas journaliser les secrets ou les données personnelles inutiles ; ne pas transmettre de données individuelles au LLM dans le périmètre proposé.

## 9. Robustesse et performance

Handlers globaux pour les exceptions métier et erreurs HTTP cohérentes. Logs pour création, affectation et transitions. Pagination, tri stable et filtrage côté base ; index à définir selon les requêtes. Sessions et connexions gérées avec un cycle de vie explicite. Tests unitaires des services, tests d'intégration PostgreSQL et tests API ; simuler le LLM pour les erreurs et délais. Aucun SLA ni objectif de charge chiffré n'est fixé par le brief.

## 10. Déploiement proposé

En local : client REST/Swagger, processus FastAPI et PostgreSQL ; Docker Compose facultatif pour reproduire l'environnement. Le LLM reste un service externe accessible par réseau. Au démarrage d'un environnement, appliquer les migrations avant de servir le trafic ; fournir une configuration d'exemple et un endpoint de santé proposé. En environnement exposé : HTTPS, secrets injectés, accès PostgreSQL non public et sauvegardes adaptées. Hébergeur, CI/CD et politique de sauvegarde restent à définir. Aucun déploiement n'a été effectué.

## 11. Décisions ouvertes

Les notifications internes REST sont retenues. Les propositions CL-01 à CL-09 de `business_rules.md` restent à valider : authentification, priorités, archivage, transitions strictes, affectation par zone, recherche, interface, périmètre du chatbot et tournées/stock. La consultation détaillée de l'historique US-23 reste également à valider. Les choix de noms de modules et de transaction partagée sont des propositions de conception, non des exigences supplémentaires du brief.

## 12. Étape suivante — LLD

Définir ERD et contraintes SQL, classes et interfaces, contrats des endpoints et erreurs, schémas Pydantic, séquences de création/transition/chatbot, stratégie de concurrence, authentification et structure détaillée des fichiers. Valider les décisions ouvertes avant implémentation.
