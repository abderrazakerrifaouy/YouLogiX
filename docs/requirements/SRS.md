# SRS — Software Requirements Specification

## YouLogiX — Plateforme intégrée de gestion logistique

| Informations | Détails |
|---|---|
| Projet | YouLogiX |
| Entreprise | YouExpress |
| Auteur | Abderrazak Errifaouy |
| Version | 1.0 |
| Statut | Document de travail — exigences à valider |
| Période du projet | Du 14 au 18 décembre 2026 |
| Charge estimée | 35 heures |

## 1. Contexte du projet

L'entreprise YouExpress, spécialisée dans la livraison de colis à l'échelle nationale au Maroc, utilise actuellement des outils manuels, notamment des fichiers Excel et des documents papier, pour gérer ses opérations logistiques.

Cette méthode entraîne plusieurs difficultés : des erreurs de saisie, une faible fiabilité des données, des retards dans le traitement des colis et une absence de suivi en temps réel.

Le projet YouLogiX consiste à développer une plateforme centralisée permettant de structurer les données logistiques, d'automatiser les flux de livraison et d'améliorer la coordination entre les différents acteurs. La plateforme intégrera également un chatbot basé sur l'intelligence artificielle pour fournir un support client.

## 2. Objectifs du projet

- Centraliser la gestion des clients expéditeurs, des destinataires, des livreurs, des zones et des colis.
- Assurer le suivi des colis tout au long de leur cycle de vie, de leur création à leur livraison.
- Faciliter l'affectation des colis aux livreurs et l'organisation des livraisons.
- Conserver un historique complet des changements de statut.
- Faciliter la recherche, le filtrage, le tri et la pagination des données.
- Informer les expéditeurs des changements de statut par des notifications internes accessibles via l'API.
- Exposer une API REST documentée.
- Fournir un chatbot intelligent pour répondre aux questions des utilisateurs concernant les services de livraison.

## 3. Acteurs du système

| ID | Acteur | Rôle |
|---|---|---|
| ACT-01 | Gestionnaire logistique | Supervise les opérations, gère les colis, les livreurs et les zones, organise les tournées et suit le stock. |
| ACT-02 | Client expéditeur | Crée des demandes de livraison, consulte ses colis, reçoit des notifications et utilise le chatbot. |
| ACT-03 | Livreur | Consulte les colis qui lui sont assignés, suit sa tournée et met à jour leur statut. |
| ACT-04 | Destinataire | Consulte le statut des colis qui lui sont destinés et utilise le chatbot de support. |

Le service LLM externe est un système tiers consommé par le backend pour le chatbot ; il ne constitue pas un utilisateur métier de la plateforme.

## 4. Exigences fonctionnelles (FR)

| ID | Fonctionnalité | Exigence |
|---|---|---|
| FR-01 | Gestion des clients expéditeurs | Permettre de créer, consulter, modifier et supprimer les fiches des clients expéditeurs, sous réserve des règles d'intégrité des données. |
| FR-02 | Gestion des destinataires | Permettre de créer, consulter, modifier et supprimer les fiches des destinataires, sous réserve des règles d'intégrité des données. |
| FR-03 | Gestion des livreurs | Permettre de créer, consulter, modifier et supprimer les fiches des livreurs et de gérer leur véhicule et leur zone assignée. |
| FR-04 | Gestion des zones de livraison | Permettre de créer, consulter, modifier et supprimer les zones de livraison, identifiées notamment par leur nom et leur code postal. |
| FR-05 | Gestion des colis | Permettre de créer une demande de livraison et de créer, consulter, modifier ou supprimer un colis en renseignant les informations nécessaires : expéditeur, destinataire, description, poids, zone et ville de destination. |
| FR-06 | Affectation des colis | Permettre au gestionnaire logistique d'assigner un colis à un livreur. |
| FR-07 | Consultation des colis assignés | Permettre au livreur de consulter les colis qui lui sont assignés ainsi que leurs zones de livraison. |
| FR-08 | Gestion du cycle de vie | Permettre la mise à jour du statut d'un colis selon les étapes prévues : créé, collecté, en stock, en transit et livré. |
| FR-09 | Historique des statuts | Enregistrer automatiquement chaque création de colis et chaque changement de statut, avec l'ancien statut, le nouveau statut, la date et l'heure ainsi que le livreur associé, le cas échéant. |
| FR-10 | Suivi des colis | Permettre aux expéditeurs de consulter leurs colis en cours et livrés, et aux destinataires de consulter l'état des colis qui leur sont destinés. |
| FR-11 | Recherche des colis | Permettre de rechercher un colis selon les critères de recherche définis lors de la conception fonctionnelle. |
| FR-12 | Filtrage des colis | Permettre de filtrer les colis par statut, zone, ville de destination et priorité. |
| FR-13 | Pagination et tri | Permettre de paginer et de trier les listes importantes afin de faciliter leur consultation. |
| FR-14 | Notifications internes | Générer automatiquement une notification destinée à l'expéditeur lors d'un changement de statut de son colis, la conserver et permettre sa consultation via l'API REST. Permettre également de consulter les notifications non lues et de marquer une notification comme lue. |
| FR-15 | Chatbot de support client | Permettre aux expéditeurs et aux destinataires de poser des questions sur le fonctionnement du service, les statuts des colis, les démarches et la réception des colis, et de recevoir une réponse générée par un modèle d'IA déjà déployé. |

### 4.1. Cycle de vie d'un colis

Le flux nominal décrit dans le brief est le suivant :

```text
Créé → Collecté → En stock → En transit → Livré
```

L'affectation à un livreur est une opération métier distincte du statut du colis. Les transitions autorisées, les éventuels retours en arrière et les conditions d'affectation seront précisés dans les règles métier.

### 4.2. Notifications internes

Conformément au choix retenu pour le projet, les notifications sont exclusivement internes et accessibles via l'API REST, sans envoi d'e-mail ni de SMS.

Le système doit permettre à l'expéditeur concerné de consulter ses notifications, d'identifier les notifications non lues et de les marquer comme lues. La création d'une notification doit être déclenchée par un changement effectif du statut du colis.

### 4.3. Chatbot de support client

Le chatbot s'appuie sur un modèle d'intelligence artificielle déjà déployé, accessible par une API REST externe. Il doit répondre aux questions relatives au service logistique sans inventer l'état réel d'un colis. L'accès du chatbot aux données individuelles des colis n'est pas défini à ce stade.

## 5. Exigences non fonctionnelles (NFR)

| ID | Catégorie | Exigence |
|---|---|---|
| NFR-01 | Architecture | Respecter la séparation des responsabilités entre les couches Router, Service, Repository et Mapper. Les routers ne doivent pas contenir de logique métier et les repositories ne doivent pas contenir de règles métier. |
| NFR-02 | Maintenabilité | Organiser le code par fonctionnalité dans des modules autonomes, avec des responsabilités clairement définies. |
| NFR-03 | Sécurité | Protéger les configurations sensibles et les données personnelles. Ne stocker aucun secret dans le dépôt Git. Les modalités de contrôle d'accès restent à définir. |
| NFR-04 | Performance | Paginer les listes importantes et éviter les requêtes inutilement coûteuses. |
| NFR-05 | Fiabilité | Garantir l'intégrité des relations et la cohérence entre le statut courant d'un colis et son historique. |
| NFR-06 | Traçabilité | Journaliser avec le module `logging` les opérations importantes, notamment la création, l'affectation et les changements de statut des colis. |
| NFR-07 | Robustesse | Centraliser la gestion des exceptions et retourner des réponses d'erreur cohérentes avec des codes HTTP adaptés et des messages clairs. |
| NFR-08 | Qualité du code | Respecter PEP 8, typer les fonctions, utiliser des noms explicites et maintenir un packaging lisible. |
| NFR-09 | Testabilité | Faciliter les tests unitaires et d'intégration des règles métier et des endpoints. |
| NFR-10 | Évolutivité | Faciliter l'ajout et la modification de fonctionnalités en limitant les impacts sur les autres modules. |
| NFR-11 | Documentation | Fournir une documentation OpenAPI/Swagger fonctionnelle et accessible via `/docs`. |
| NFR-12 | Résilience | Gérer les délais d'attente, les erreurs et les indisponibilités de l'API externe du chatbot sans compromettre les autres fonctionnalités du système. |

Les exigences relatives à la testabilité, à la résilience du chatbot et à la protection des données personnelles complètent les exigences explicites du brief. Aucun objectif chiffré de latence, de disponibilité ou de charge n'est imposé par le brief ; ces objectifs pourront être définis si nécessaire.

## 6. Contraintes techniques

| Composant | Technologie ou contrainte |
|---|---|
| Langage | Python |
| Framework backend | FastAPI |
| Base de données | PostgreSQL |
| ORM | SQLAlchemy 2 |
| Validation et sérialisation | Pydantic 2 |
| Migrations | Alembic |
| Architecture | Monolithe modulaire avec Clean Architecture légère |
| Organisation | Feature-based (organisation par fonctionnalité) |
| Séparation des couches | Router → Service → Repository → Base de données |
| Mapping | Fonctions explicites dans un fichier `mapper.py` par module, du modèle SQLAlchemy vers le schéma Pydantic |
| Injection de dépendances | `Depends()` de FastAPI |
| Gestion des exceptions | Exceptions métier personnalisées et handlers globaux |
| Documentation API | OpenAPI / Swagger (`/docs`) |
| Journalisation | Module `logging` de Python |
| Configuration | `pydantic-settings`, `.env` et `.env.example` |
| Chatbot | Consommation d'un modèle déjà déployé via API REST avec `httpx` |
| Versionnement | Git / GitHub |
| Gestion de projet | Jira |

## 7. Périmètre du projet (Scope)

### 7.1. In Scope — Inclus dans le projet

- API REST de gestion des clients expéditeurs, destinataires, livreurs, zones et colis.
- Affectation des colis aux livreurs et consultation des colis assignés.
- Suivi du cycle de vie des colis et historique automatique des statuts.
- Recherche, filtrage, pagination et tri des listes importantes.
- Notifications internes accessibles via l'API REST.
- Chatbot de support client consommant une API d'IA externe.
- Persistance des données, migrations, validation, gestion des erreurs et journalisation.
- Documentation OpenAPI/Swagger et instructions d'installation.

### 7.2. Out of Scope — Exclusions proposées

Les fonctionnalités suivantes ne sont pas demandées explicitement par le brief et ne sont pas retenues dans le périmètre proposé :

- Application mobile native.
- Paiement en ligne et facturation automatisée.
- Géolocalisation GPS en temps réel des véhicules ou des colis.
- Entraînement ou fine-tuning d'un modèle d'intelligence artificielle.
- Architecture microservices.
- Optimisation des tournées par un algorithme d'intelligence artificielle.
- Gestion avancée de plusieurs entrepôts.
- Envoi des notifications par SMS ou par e-mail (exclusion retenue pour les notifications internes).

Le suivi par statut reste inclus. L'exclusion de la géolocalisation GPS ne supprime pas cette fonctionnalité. Le besoin éventuel d'une interface web et le niveau de détail de la gestion des tournées et du stock restent à clarifier.

## 8. Points à clarifier avant la conception détaillée

| ID | Sujet | Question ou décision attendue |
|---|---|---|
| CL-01 | Authentification et autorisation | Définir le mécanisme d'identification, les comptes éventuels et les droits de chaque acteur, notamment pour protéger les colis et les notifications individuels. |
| CL-02 | Priorité des colis | Le filtrage par priorité est demandé, mais l'attribut priorité est absent de la liste des champs du brief. Définir les valeurs, la valeur par défaut et les règles associées. |
| CL-03 | Suppression des données | Définir la politique de suppression et les restrictions liées aux entités référencées, afin de préserver l'historique des colis. |
| CL-04 | Transitions de statut | Définir les transitions autorisées, les éventuels retours en arrière et les conditions de changement de statut. |
| CL-05 | Affectation des livreurs | Définir les conditions d'affectation, les éventuelles réaffectations et les contraintes liées aux zones. |
| CL-06 | Identification et recherche des colis | Définir les critères de recherche et déterminer si un numéro de suivi distinct est nécessaire. |
| CL-07 | Interface utilisateur | Confirmer si une interface graphique est requise en complément de l'API REST. |
| CL-08 | Périmètre du chatbot | Confirmer si le chatbot répond uniquement aux questions générales ou doit également accéder aux données individuelles des colis. |
| CL-09 | Tournées et stock | Préciser si une gestion dédiée des tournées et du stock est nécessaire ou si l'affectation et les statuts des colis suffisent. |

## 9. Critères généraux de validation

Le projet sera considéré conforme aux exigences retenues lorsque :

- Les fonctionnalités FR-01 à FR-15 sont implémentées et vérifiées, conformément aux règles métier validées.
- La création et les changements de statut des colis alimentent automatiquement l'historique.
- Les notifications internes sont générées et consultables via l'API selon les droits de l'expéditeur.
- La recherche, le filtrage, la pagination et le tri fonctionnent sur les listes concernées.
- Le chatbot communique effectivement avec un modèle externe via son API REST et gère les erreurs de communication.
- L'architecture et les technologies respectent les contraintes du brief.
- La base de données peut être initialisée et mise à jour via les migrations Alembic.
- Les erreurs sont correctement traitées et les opérations importantes sont journalisées.
- La documentation Swagger permet de consulter et de tester les endpoints.
- Le dépôt GitHub est documenté et ne contient aucun secret.

Les critères d'acceptation détaillés par fonctionnalité seront définis dans la phase de conception fonctionnelle.

## 10. Référence et décisions

- **Source principale :** brief pédagogique « YouLogiX – Plateforme Intégrée de Gestion Logistique », assigné le 14 décembre 2026.
- **Décision validée pendant l'analyse :** notifications internes via API REST, sans SMS ni e-mail.
- **Précisions proposées :** opérations CRUD pour les ressources de référence, protection des données, testabilité, résilience du chatbot et exclusions de périmètre non explicitement demandées.
- **Décisions en attente :** voir section 8. Les détails d'architecture, les schémas de données, les endpoints et les règles métier détaillées seront définis lors des phases suivantes.
