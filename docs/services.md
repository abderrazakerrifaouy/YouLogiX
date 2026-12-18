# YouLogiX — Rapport de livraison de la couche Service

> Ce rapport décrit la première livraison des services. La [livraison de l’API REST](api-rest.md) ajoute notamment les droits d’accès, le service de notifications, la création d’un destinataire avec son envoi et la configuration du LLM dans Compose.

## Interfaces et dépendances

Les noms anglais suivent les modules, modèles et exceptions du dépôt. Les services de données sont synchrones. Les dépendances de `app/core/dependencies.py` les construisent à partir de la session `get_db` de FastAPI. Les constructeurs acceptent aussi des repositories injectés en test.

| Service | Méthodes publiques | Dépendances directes |
| --- | --- | --- |
| `ZoneService` | `create`, `get_by_id`, `get_all`, `get_by_postal_code`, `update`, `delete` | `ZoneRepository` |
| `SenderService` (client expéditeur) | `create`, `get_by_id`, `get_all`, `get_by_email`, `update`, `delete` | `SenderRepository` |
| `RecipientService` (destinataire) | `create`, `get_by_id`, `get_all`, `get_by_phone`, `update`, `delete` | `RecipientRepository` |
| `DriverService` (livreur) | `create`, `get_by_id`, `get_all`, `get_by_zone`, `update`, `delete`, `assign_zone` | `DriverRepository`, `ZoneRepository`, `StatusHistoryRepository` |
| `StatusHistoryService` (historique) | `add_history`, `get_by_parcel_id`, `get_last_status`, `get_all` | `StatusHistoryRepository`, `ParcelRepository` |
| `ParcelService` (colis) | `create`, `get_by_id`, `get_all`, `update`, `delete`, `assign_driver`, `change_status`, `get_by_sender`, `get_by_recipient`, `get_by_driver`, `get_by_zone`, `get_by_status`, `get_tracking` | `ParcelRepository`, `SenderRepository`, `RecipientRepository`, `ZoneRepository`, `DriverRepository`, `StatusHistoryService`, `NotificationRepository` |
| `ChatbotService` | `ask` et `check_health` asynchrones, `build_prompt` synchrone | `LLMClient`, construit avec `httpx.AsyncClient` et `LLMSettings` |

## Règles et choix d'implémentation

- Les modèles contiennent des colonnes texte assorties de contraintes SQL. Les types Python `ParcelStatus` et `Priority` reprennent ces valeurs. Les schémas Pydantic métier et les mappers étaient absents. Les nouveaux schémas refusent les champs inconnus, les chaînes vides et les modifications vides. Une modification partielle ne touche que les champs fournis. Un e-mail explicitement nul est effacé.
- Une zone est unique sur le couple final `name`, `postal_code`. Les zéros initiaux sont conservés. Le contrôle exclut l'identifiant courant. Chaque composante peut se répéter séparément.
- Les e-mails et téléphones ne sont pas uniques. Les recherches exactes renvoient donc des listes. Un destinataire peut recevoir plusieurs colis de plusieurs expéditeurs. Les références de colis archivés protègent aussi les fiches contre la suppression. Une zone avec livreur et un livreur mentionné dans le journal restent protégés.
- Un changement de zone du livreur passe par le même contrôle lors d'un `update` ou d'un `assign_zone`. Il est bloqué tant que le livreur a des colis actifs. Après livraison, il peut changer de zone, mais sa fiche demeure référencée.
- La création utilise des identifiants existants d'expéditeur, de destinataire et de zone. Le poids décimal est compris entre 0,001 et 999 999,999 kg. La priorité vaut `normal` par défaut et accepte aussi `low` et `high`. Le colis commence à `created`, sans livreur. La création simultanée d'une fiche destinataire, évoquée dans la proposition REST, dépasse le scénario demandé.
- Le schéma de modification du colis autorise description, poids, zone, ville et priorité. L'expéditeur et le destinataire sont immuables dans le repository. L'affectation et le statut ont leurs propres méthodes. Une nouvelle affectation doit respecter la zone. Réaffectation et retrait avec `assign_driver(id, None)` sont possibles avant la collecte. Une affectation identique ne crée aucun événement.
- La progression est stricte, de `created` vers `collected`, puis `in_stock`, `in_transit` et `delivered`. Une répétition par le livreur affecté ne produit aucune écriture. Le dernier état est terminal. Le paramètre optionnel `driver_id` contrôle la concordance de l'affectation. Il ne prouve aucune identité. Le dépôt ne contient pas d'authentification.
- `delete` archive seulement un colis créé et non affecté, conformément à `ck_parcels_archive`. Il conserve le journal détaillé. Le suivi ordinaire exclut les archives et ne présente que le numéro de colis, le statut et les étapes horodatées.
- Les listes renvoient des schémas de lecture et reprennent `PageOptions` avec `limit` de 1 à 100, `offset`, `sort` et `direction`. L'historique suit par défaut l'ordre croissant de `changed_at` puis de l'identifiant. Les filtres colis se combinent par ET, y compris `q`, `parcel_id`, `sender_id`, `recipient_id`, `driver_id`, `zone_id`, `status`, `priority`, `destination_city`, `created_from` inclus et `created_to` exclu. Les archives sont masquées sauf demande explicite avec `include_archived=True`.

## Transactions

Chaque opération d'écriture possède sa transaction sur une session dédiée. Les constructeurs vérifient que les participants utilisent cette même session. Les repositories exécutent déjà un `flush()`. Le service valide la réponse Pydantic avant son unique `commit()`. En cas d'échec, il annule les écritures et propage les erreurs inattendues. Les violations PostgreSQL d'unicité, de référence, de nullabilité et de contrôle sont traduites en exceptions métier. Les handlers globaux ne publient que les messages prédéfinis.

La création insère le colis puis l'événement initial avec ancien statut et livreur nuls. PostgreSQL attribue l'heure. Un changement effectif écrit ensemble le statut, l'événement et la notification interne destinée à l'expéditeur, suivant FR-14 du [SRS](requirements/SRS.md) et la [conception détaillée](system_design/lld/LLD.md). Aucun envoi externe n'est effectué. Le journal ne valide jamais de transaction de son côté.

Les opérations qui verrouillent un livreur et un colis prennent les verrous dans cet ordre. Le service relit l'affectation et le statut après l'attente. Le contrôle de concurrence utilise deux sessions PostgreSQL distinctes.

## Chatbot

Le contrat a été vérifié sur l'instance locale par `GET /openapi.json`, `GET /v1/models`, `GET /health` et `POST /v1/chat/completions`. Le client lit `choices[0].message.content`. L'export local refuse les instructions système personnalisées et limite la génération à 96 jetons. Deux exemples fixes en français guident le modèle.

| Variable | Valeur par défaut | Usage |
| --- | --- | --- |
| `LLM_BASE_URL` | `http://llm:8000` | Nom réel du service Compose. Depuis Windows, utiliser `http://127.0.0.1:8001`. |
| `LLM_TIMEOUT` | `60` | Délai HTTPX en secondes |
| `LLM_MODEL` | `e-commerce-support` | Identifiant publié par le fournisseur |

Les valeurs peuvent être injectées dans le processus ou lues depuis un fichier `.env` accessible à l'application. Le Compose existant ne transmet pas explicitement les variables `LLM_*` au conteneur API. Ses valeurs par défaut permettent de joindre le service sur le réseau Compose.

Le chatbot reformule les questions en thèmes généraux prédéfinis. Il ne transmet ni le texte libre, ni les fiches clients, ni les identifiants de colis. Le suivi individuel détecté est orienté vers YouLogiX sans appel réseau. La reconnaissance des thèmes est heuristique. Le modèle peut répondre hors sujet, dans une autre langue ou dépasser le délai. Les erreurs de transport, les dépassements de délai et les réponses invalides ou tronquées ont des erreurs métier distinctes. Le contrôle de santé renvoie `False` en cas d'indisponibilité.

## Vérifications du 18 décembre 2026

L'environnement local isolé utilise uv, Python 3.12.16, SQLAlchemy 2.0.59 et PostgreSQL 16. La plage de versions de `requirements.txt` accepte également SQLAlchemy 2.1, dont les annotations de requêtes diffèrent de celles du dépôt. Le contrôle de typage final porte sur la branche 2.0 demandée.

| Contrôle | Résultat |
| --- | --- |
| Migration Alembic sur une base PostgreSQL jetable | Révision `2ff933faab48` appliquée |
| `uv run python -m pytest -q --tb=short` | 86 réussites en 7,53 s, dont 39 tests unitaires et 47 tests d'intégration, aucun test ignoré |
| Deux demandes concurrentes de collecte | Une transition, une seule notification, deux événements en comptant la création |
| Échecs après insertion et pendant une transition | Annulation vérifiée, y compris sur la contrainte réelle `ck_status_history_step`, puis réutilisation réussie de la session |
| `uv run ruff check app tests` | Aucun diagnostic |
| `uv run ruff format --check` sur les fichiers Python créés ou déplacés | 34 fichiers conformes |
| mypy sur `app` et `tests`, avec `pydantic.mypy` et `explicit_package_bases = True` | Aucune erreur sur 60 fichiers |
| Contrôle manuel du LLM local via les dépendances du service | Santé positive et réponse « Le colis est en cours de transport. » pour la signification du statut en transit avec un délai configuré de 60 secondes |

Les tests automatisés du chatbot utilisent des simulations. L'essai réel est distinct de pytest. Le premier essai libre a dépassé 60 secondes et une génération longue a été tronquée. Le résultat final confirme le fonctionnement sur la question testée, sans garantie de délai ou de pertinence sur tous les thèmes.

Pour rejouer les tests SQL, utiliser une base PostgreSQL dédiée et migrée dont le nom se termine par `_test`. Les fixtures vérifient `TEST_DATABASE_URL` et le nom effectif de la base. En l'absence de cette variable, pytest ignore les tests PostgreSQL. Le test concurrent valide ses propres données pour les rendre visibles aux deux connexions, puis les retire par identifiant. La campagne de livraison a utilisé une instance temporaire sans volume de développement, arrêtée après chaque exécution.

## Fichiers

| Fichiers créés | Rôle |
| --- | --- |
| `app/core/dependencies.py` | Injection FastAPI |
| `app/shared/schema.py`, `app/shared/contact_schema.py`, `app/shared/transaction.py` | Validation partagée et gestion des écritures |
| `app/features/zones/{schema,mapper,service}.py` | Zones |
| `app/features/senders/{schema,mapper,service}.py` | Expéditeurs |
| `app/features/recipients/{schema,mapper,service}.py` | Destinataires |
| `app/features/drivers/{schema,mapper,service}.py` | Livreurs |
| `app/features/tracking/{schema,mapper,service}.py` | Journal et suivi |
| `app/features/parcels/{schema,mapper,policy,service}.py` | Colis et transitions |
| `app/features/chatbot/{client,schema,service}.py` | Adaptateur HTTP et support |
| `tests/unit/services/{test_chatbot,test_parcel_rules,test_reference_rules}.py` | Tests unitaires avec simulations |
| `tests/integration/services/{conftest,test_concurrency,test_parcel_service,test_reference_services}.py` | Tests PostgreSQL des services |
| `docs/services.md` | Ce rapport |

| Fichiers modifiés ou déplacés | Changement |
| --- | --- |
| `.env.example`, `app/core/config.py` | Configuration du LLM |
| `app/core/errors.py` | Erreur de réponse LLM invalide |
| `app/core/handlers.py`, `app/core/logging.py` | Enregistrement typé des handlers et convertisseur UTC |
| `app/features/zones/repository.py` | Verrou de zone par identifiant |
| `app/features/tracking/repository.py` | Lecture paginée de tout le journal |
| `app/features/parcels/repository.py` | Annotation de la table des filtres |
| `tests/integration/repositories/conftest.py` vers `tests/integration/conftest.py` | Réutilisation des fixtures et des protections de la base de test |
| `tests/integration/repositories/test_parcels.py`, `tests/integration/repositories/test_references.py` | Correction du typage des tests existants, mêmes scénarios |

Aucun changement des modèles SQLAlchemy, migrations, fichiers Docker, dépendances de production ou routes REST. Les contrôles d'accès par rôle restent hors de cette livraison.
