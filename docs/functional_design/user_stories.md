# User Stories — YouLogiX

## Plateforme intégrée de gestion logistique

| Information | Détail |
|---|---|
| Projet | YouLogiX |
| Entreprise | YouExpress |
| Auteur | Abderrazak Errifaouy |
| Version | 1.0 |
| Statut | Document de travail — à valider |
| Phase | Conception fonctionnelle |
| Références | Brief YouLogiX et [SRS.md](../requirements/SRS.md) |

## 1. Objectif du document

Ce document décrit les besoins des acteurs de YouLogiX sous forme de User Stories. Chaque story exprime une fonctionnalité du point de vue de son utilisateur, ainsi que sa finalité métier. Les identifiants FR renvoient aux exigences fonctionnelles définies dans le SRS.

Les règles métier détaillées et les critères d'acceptation seront définis dans les documents dédiés. Les choix techniques d'implémentation ne sont pas fixés ici.

## 2. Format d'une User Story

> En tant que [acteur], je veux [fonctionnalité], afin de [objectif].

- **Qui ?** L'acteur concerné.
- **Quoi ?** La fonctionnalité souhaitée.
- **Pourquoi ?** La valeur métier attendue.

## 3. Acteurs du système

Les identifiants des acteurs sont conservés tels qu'ils figurent dans le SRS.

| ID | Acteur | Responsabilité principale |
|---|---|---|
| ACT-01 | Gestionnaire logistique | Superviser les opérations et gérer les ressources et les colis. |
| ACT-02 | Client expéditeur | Créer et suivre ses envois, consulter ses notifications et utiliser le support. |
| ACT-03 | Livreur | Consulter ses colis assignés et mettre à jour leur statut. |
| ACT-04 | Destinataire | Suivre les colis qui lui sont destinés et utiliser le support. |

## 4. User Stories — Client expéditeur (ACT-02)

### US-01 — Créer une demande de livraison

**Exigence liée :** FR-05  
**User Story :** En tant que client expéditeur, je veux créer une demande de livraison en renseignant les informations du destinataire et du colis, afin d'envoyer un colis à son destinataire.

### US-02 — Consulter mes colis

**Exigences liées :** FR-05, FR-10, FR-13  
**User Story :** En tant que client expéditeur, je veux consulter la liste de mes colis en cours et livrés, afin de suivre l'ensemble de mes envois.

### US-03 — Suivre un colis

**Exigences liées :** FR-09, FR-10  
**User Story :** En tant que client expéditeur, je veux consulter le statut actuel de l'un de mes colis et les étapes enregistrées de sa livraison, afin de connaître son avancement.

### US-04 — Consulter mes notifications

**Exigence liée :** FR-14  
**User Story :** En tant que client expéditeur, je veux consulter mes notifications internes, y compris les notifications non lues, afin d'être informé des changements de statut de mes colis.

### US-05 — Marquer une notification comme lue

**Exigence liée :** FR-14  
**User Story :** En tant que client expéditeur, je veux marquer l'une de mes notifications comme lue, afin de distinguer les informations déjà consultées des nouvelles notifications.

### US-06 — Utiliser le chatbot de support

**Exigence liée :** FR-15  
**User Story :** En tant que client expéditeur, je veux poser des questions au chatbot sur le fonctionnement du service, les statuts des colis et les démarches à suivre, afin d'obtenir une réponse rapide.

## 5. User Stories — Destinataire (ACT-04)

### US-07 — Suivre les colis qui me sont destinés

**Exigences liées :** FR-09, FR-10  
**User Story :** En tant que destinataire, je veux consulter le statut actuel des colis qui me sont destinés et leur avancement, afin de savoir où en est leur livraison.

### US-08 — Utiliser le chatbot de support

**Exigence liée :** FR-15  
**User Story :** En tant que destinataire, je veux poser des questions au chatbot concernant la réception de mon colis et les démarches associées, afin d'obtenir une réponse rapide.

## 6. User Stories — Livreur (ACT-03)

### US-09 — Consulter mes colis assignés

**Exigences liées :** FR-07, FR-13  
**User Story :** En tant que livreur, je veux consulter la liste des colis qui me sont assignés et leurs zones de livraison, afin d'organiser ma tournée et mes interventions.

### US-10 — Mettre à jour le statut d'un colis

**Exigences liées :** FR-08, FR-09, FR-14  
**User Story :** En tant que livreur, je veux mettre à jour le statut d'un colis qui m'est assigné, selon les transitions autorisées, afin de refléter l'avancement réel de sa collecte et de sa livraison.

## 7. User Stories — Gestionnaire logistique (ACT-01)

### US-11 — Gérer les clients expéditeurs

**Exigences liées :** FR-01, FR-13  
**User Story :** En tant que gestionnaire logistique, je veux créer, consulter, modifier et supprimer les fiches des clients expéditeurs dans le respect des règles d'intégrité, afin de maintenir des informations fiables sur les expéditeurs.

### US-12 — Gérer les destinataires

**Exigences liées :** FR-02, FR-13  
**User Story :** En tant que gestionnaire logistique, je veux créer, consulter, modifier et supprimer les fiches des destinataires dans le respect des règles d'intégrité, afin de disposer des informations nécessaires à la livraison des colis.

### US-13 — Gérer les livreurs

**Exigences liées :** FR-03, FR-13  
**User Story :** En tant que gestionnaire logistique, je veux créer, consulter, modifier et supprimer les fiches des livreurs ainsi que renseigner leur véhicule et leur zone assignée, afin d'organiser les ressources de livraison.

### US-14 — Gérer les zones de livraison

**Exigences liées :** FR-04, FR-13  
**User Story :** En tant que gestionnaire logistique, je veux créer, consulter, modifier et supprimer les zones de livraison en renseignant notamment leur nom et leur code postal, afin de structurer les secteurs de livraison.

### US-15 — Créer un colis

**Exigences liées :** FR-05, FR-08, FR-09  
**User Story :** En tant que gestionnaire logistique, je veux créer un colis en renseignant son expéditeur, son destinataire, sa description, son poids, sa zone et sa ville de destination, afin de lancer le processus de livraison.

### US-16 — Consulter les colis

**Exigences liées :** FR-05, FR-13  
**User Story :** En tant que gestionnaire logistique, je veux consulter la liste de tous les colis et les informations détaillées de chacun, afin de superviser l'état global des livraisons.

### US-17 — Assigner un colis à un livreur

**Exigences liées :** FR-06, FR-07  
**User Story :** En tant que gestionnaire logistique, je veux assigner un colis à un livreur, afin de répartir les colis et de planifier les tournées de livraison.

### US-18 — Modifier un colis

**Exigence liée :** FR-05  
**User Story :** En tant que gestionnaire logistique, je veux modifier les informations d'un colis selon les règles métier autorisées, afin de corriger les informations erronées ou obsolètes.

### US-19 — Supprimer un colis

**Exigence liée :** FR-05  
**User Story :** En tant que gestionnaire logistique, je veux supprimer un colis lorsque les règles métier l'autorisent, afin de gérer les enregistrements erronés ou obsolètes sans compromettre la traçabilité.

### US-20 — Rechercher un colis

**Exigence liée :** FR-11  
**User Story :** En tant que gestionnaire logistique, je veux rechercher un colis selon les critères de recherche retenus, afin de retrouver rapidement un envoi précis.

### US-21 — Filtrer les colis

**Exigence liée :** FR-12  
**User Story :** En tant que gestionnaire logistique, je veux filtrer les colis par statut, zone, ville de destination et priorité, afin d'afficher uniquement les colis correspondant à mes besoins opérationnels.

### US-22 — Paginer et trier les listes

**Exigence liée :** FR-13  
**User Story :** En tant que gestionnaire logistique, je veux consulter les listes importantes sous forme de pages et pouvoir les trier selon les critères autorisés, afin de naviguer facilement dans les données.

### US-23 — Consulter l'historique des statuts

**Exigence liée :** FR-09  
**Statut :** Proposition de conception fonctionnelle à valider.  
**User Story :** En tant que gestionnaire logistique, je veux consulter l'historique des statuts d'un colis, afin de retracer les étapes de sa livraison et d'analyser les éventuelles anomalies.

## 8. Comportements transversaux

Les comportements suivants complètent les User Stories. Ils ne sont pas des actions manuelles supplémentaires pour les utilisateurs.

| ID | Comportement attendu | Exigence liée |
|---|---|---|
| CT-01 | Enregistrer automatiquement la création de chaque colis dans son historique, avec un ancien statut absent et le nouveau statut « créé ». | FR-09 |
| CT-02 | Enregistrer automatiquement chaque changement effectif de statut, avec l'ancien statut, le nouveau statut, la date et l'heure et le livreur associé le cas échéant. | FR-09 |
| CT-03 | Générer et conserver une notification interne destinée à l'expéditeur lors de chaque changement effectif de statut. Les notifications sont consultables via l'API REST, sans e-mail ni SMS. | FR-14 |
| CT-04 | Appliquer la pagination et le tri à toutes les listes importantes, y compris celles des autres acteurs, selon les critères autorisés. | FR-13 |
| CT-05 | Limiter la consultation des colis et notifications individuels aux acteurs concernés, selon les droits qui seront définis dans les règles métier. | FR-07, FR-10, FR-14 ; NFR-03 |
| CT-06 | Consommer le modèle d'IA déjà déployé via son API REST pour les réponses du chatbot. Ne pas inventer l'état réel d'un colis. | FR-15 |

## 9. Matrice de traçabilité FR / User Stories

| Exigence | User Stories associées |
|---|---|
| FR-01 — Clients expéditeurs | US-11 |
| FR-02 — Destinataires | US-12 |
| FR-03 — Livreurs | US-13 |
| FR-04 — Zones | US-14 |
| FR-05 — Colis | US-01, US-02, US-15, US-16, US-18, US-19 |
| FR-06 — Affectation | US-17 |
| FR-07 — Colis assignés | US-09, US-17 |
| FR-08 — Cycle de vie | US-10, US-15 |
| FR-09 — Historique | US-03, US-07, US-10, US-15, US-23 ; CT-01, CT-02 |
| FR-10 — Suivi | US-02, US-03, US-07 |
| FR-11 — Recherche | US-20 |
| FR-12 — Filtrage | US-21 |
| FR-13 — Pagination et tri | US-02, US-09, US-11, US-12, US-13, US-14, US-16, US-22 ; CT-04 |
| FR-14 — Notifications internes | US-04, US-05, US-10 ; CT-03, CT-05 |
| FR-15 — Chatbot | US-06, US-08 ; CT-06 |

## 10. Points à valider avant les règles métier

- **CL-01 — Authentification et autorisation :** préciser le mécanisme d'identification et les droits d'accès de chaque acteur. Aucune story de connexion ou de création de compte n'est ajoutée comme exigence confirmée à ce stade.
- **CL-02 — Priorité :** définir les valeurs autorisées et la valeur par défaut.
- **CL-03 — Suppression :** définir les conditions de suppression des colis et des ressources référencées, en préservant l'historique.
- **CL-04 — Transitions :** définir les transitions de statut autorisées et les cas de retour en arrière éventuels.
- **CL-05 — Affectation :** définir les conditions d'affectation et de réaffectation d'un colis, notamment les contraintes de zone.
- **CL-06 — Recherche :** définir les critères de recherche et le besoin éventuel d'un numéro de suivi distinct.
- **CL-07 — Interface :** confirmer le besoin d'une interface graphique ; les fonctionnalités sont décrites indépendamment de l'interface.
- **CL-08 — Chatbot :** confirmer si le chatbot doit accéder aux données individuelles des colis. À ce stade, les stories portent sur le support et les questions relatives au service.
- **CL-09 — Tournées et stock :** confirmer si une gestion dédiée est nécessaire au-delà de l'affectation des colis et des statuts.

## 11. Décisions et hypothèses

- **Décision retenue :** notifications internes pour l'expéditeur, accessibles via API REST, sans e-mail ni SMS.
- **Découpage proposé :** 23 User Stories, réparties entre les quatre acteurs. Les opérations CRUD des ressources de référence sont regroupées par ressource ; elles pourront être décomposées en tâches Jira.
- **Précisions proposées :** la consultation détaillée de l'historique pour le gestionnaire (US-23) et l'attribution au gestionnaire des opérations CRUD des ressources de référence découlent des exigences de traçabilité et de gestion du SRS. Les droits exacts et les détails de visibilité restent à valider.
- Le flux nominal du colis est « créé → collecté → en stock → en transit → livré ». L'affectation est une opération distincte et ne constitue pas un statut supplémentaire.
- Aucun entraînement de modèle, système de paiement, suivi GPS ou envoi d'e-mail/SMS n'est ajouté à ces stories.

## 12. Synthèse

| Acteur | Nombre de User Stories |
|---|---:|
| Client expéditeur | 6 |
| Destinataire | 2 |
| Livreur | 2 |
| Gestionnaire logistique | 13 |
| **Total** | **23** |

Les 15 exigences fonctionnelles du SRS sont couvertes par les User Stories et les comportements transversaux. Cette couverture documentaire ne signifie pas que les fonctionnalités sont déjà implémentées ou validées.

**Étape suivante :** formaliser les règles métier dans `business_rules.md`, puis définir les critères d'acceptation dans `acceptance_criteria.md` et réaliser le diagramme des cas d'utilisation dans `use_case.puml`.
