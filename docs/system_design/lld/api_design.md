# YouLogiX · Contrat REST

[Guide LLD](LLD.md) · [Contrat OpenAPI 3.0.3](openapi.json) · [Séquences](sequence_diagram.puml)

Le préfixe commun est `/api/v1`. Les corps sont en JSON UTF-8. Une réponse `204` est vide. Le contrat contient **37 opérations sur 21 chemins**. Les tests comparent ce document de référence à `/openapi.json` généré par FastAPI. Swagger est servi sur `/docs`.

## 1. Accès et authentification

`POST /auth/login` vérifie l’adresse e-mail et le mot de passe Argon2id et retourne `access_token`, `token_type`, `expires_in` et `user`. Fournir ensuite `Authorization: Bearer <JWT>`. Le serveur valide la signature HS256, l’expiration et les champs requis. Il vérifie l’existence du compte, son activation et la version du jeton. Le rôle et le profil proviennent de PostgreSQL. Le gestionnaire utilise son identifiant de compte comme profil.

`GET /auth/me` renvoie les champs publics `id`, `email`, `role`, `profile_id`. `PATCH /auth/password` vérifie `current_password`, enregistre le hachage de `new_password` et incrémente `token_version` dans la même transaction. Une nouvelle connexion est alors nécessaire. Aucune inscription publique n’est exposée.

Une dépendance FastAPI fournit `ActorContext(role, profile_id)`. L’expéditeur voit ses envois, le destinataire ses réceptions et le livreur ses affectations courantes. Les filtres et les totaux se limitent à ce périmètre.

## 2. Catalogue des opérations

| Méthode et chemin relatif | Profils admis | Corps | Succès | User Stories |
|---|---|---|---|---|
| `POST /auth/login` | public | LoginRequest | 200 LoginResponse | Authentification |
| `GET /auth/me` | tous les comptes actifs | — | 200 UserRead | Authentification |
| `PATCH /auth/password` | tous les comptes actifs | PasswordChange | 204 sans contenu | Authentification |
| `GET /senders` | gestionnaire | — | 200 SenderPage | US-11, US-22 |
| `POST /senders` | gestionnaire | SenderCreate | 201 SenderRead | US-11 |
| `GET /senders/{id}` | gestionnaire | — | 200 SenderRead | US-11 |
| `PATCH /senders/{id}` | gestionnaire | SenderPatch | 200 SenderRead | US-11 |
| `DELETE /senders/{id}` | gestionnaire | — | 204 sans contenu | US-11 |
| `GET /recipients` | gestionnaire | — | 200 RecipientPage | US-12, US-22 |
| `POST /recipients` | gestionnaire | RecipientCreate | 201 RecipientRead | US-12 |
| `GET /recipients/{id}` | gestionnaire | — | 200 RecipientRead | US-12 |
| `PATCH /recipients/{id}` | gestionnaire | RecipientPatch | 200 RecipientRead | US-12 |
| `DELETE /recipients/{id}` | gestionnaire | — | 204 sans contenu | US-12 |
| `GET /drivers` | gestionnaire | — | 200 DriverPage | US-13, US-22 |
| `POST /drivers` | gestionnaire | DriverCreate | 201 DriverRead | US-13 |
| `GET /drivers/{id}` | gestionnaire | — | 200 DriverRead | US-13 |
| `PATCH /drivers/{id}` | gestionnaire | DriverPatch | 200 DriverRead | US-13 |
| `DELETE /drivers/{id}` | gestionnaire | — | 204 sans contenu | US-13 |
| `GET /zones` | gestionnaire | — | 200 ZonePage | US-14, US-22 |
| `POST /zones` | gestionnaire | ZoneCreate | 201 ZoneRead | US-14 |
| `GET /zones/{id}` | gestionnaire | — | 200 ZoneRead | US-14 |
| `PATCH /zones/{id}` | gestionnaire | ZonePatch | 200 ZoneRead | US-14 |
| `DELETE /zones/{id}` | gestionnaire | — | 204 sans contenu | US-14 |
| `POST /parcels` | gestionnaire, expéditeur | ParcelCreate | 201 ParcelRead | US-01, US-15 |
| `GET /parcels` | gestionnaire, expéditeur, destinataire, livreur | — | 200 ParcelPage | US-02, US-09, US-16, US-20, US-21, US-22 |
| `GET /parcels/{id}` | gestionnaire | — | 200 ParcelRead | US-16 |
| `PATCH /parcels/{id}` | gestionnaire | ParcelPatch | 200 ParcelRead | US-18 |
| `DELETE /parcels/{id}` | gestionnaire | — | 204 sans contenu | US-19 |
| `PUT /parcels/{id}/assignment` | gestionnaire | Assignment | 200 ParcelRead | US-17 |
| `DELETE /parcels/{id}/assignment` | gestionnaire | — | 204 sans contenu | US-17 |
| `PATCH /parcels/{id}/status` | livreur | StatusChange | 200 ParcelRead | US-10 |
| `GET /parcels/{id}/tracking` | gestionnaire, expéditeur, destinataire | — | 200 TrackingRead | US-03, US-07 |
| `GET /parcels/{id}/history` | gestionnaire | — | 200 HistoryList | US-23 |
| `GET /notifications` | expéditeur | — | 200 NotificationPage | US-04 |
| `PATCH /notifications/{id}/read` | expéditeur | — | 200 NotificationRead | US-05 |
| `POST /chatbot` | expéditeur, destinataire | ChatQuestion | 200 ChatReply | US-06, US-08 |
| `GET /health` | public | — | 200 Health | Exploitation |

Les schémas précis, les paramètres et les erreurs par opération sont dans [openapi.json](openapi.json). Les opérations sur les référentiels et la consultation de l’historique détaillé suivent les hypothèses BR-01 et US-23.

## 3. Créer et affecter

Un gestionnaire crée un colis via `POST /api/v1/parcels`. Dans cet exemple, la fiche du destinataire existe déjà.

```json
{"sender_id":12,"recipient_id":31,"zone_id":3,"destination_city":"Safi","description":"Deux livres","weight_kg":1.25,"priority":"normal"}
```

Réponse attendue avec le code `201` après validation de la transaction.

```json
{"id":42,"sender_id":12,"recipient_id":31,"zone_id":3,"driver_id":null,"destination_city":"Safi","description":"Deux livres","weight_kg":1.25,"priority":"normal","status":"created","created_at":"2026-12-16T08:00:00Z"}
```

Le gestionnaire doit fournir `sender_id`. L’expéditeur omet `sender_id` et `priority`, qui proviennent de son profil et de la valeur par défaut. Interdire toute tentative de substitution. Fournir exactement un champ parmi `recipient_id` et `recipient`. Pour un expéditeur, limiter la réutilisation aux fiches explicitement autorisées, par exemple liées à un de ses envois antérieurs. À défaut, recueillir de nouvelles coordonnées pour cet envoi. Aucune liste globale des destinataires n’est accessible à l’expéditeur.

```json
{"recipient":{"first_name":"Amina","last_name":"Exemple","phone":"+212000000000","address":"Adresse fictive, Safi"},"zone_id":3,"destination_city":"Safi","description":"Deux livres","weight_kg":1.25}
```

- `PUT /parcels/42/assignment` reçoit `{"driver_id":7}`. Le même livreur redemandé sur un colis créé ne produit aucun nouvel événement. Le retrait avant collecte se fait par `DELETE` sur le même chemin.
- `PATCH /parcels/42` accepte les seuls champs de `ParcelPatch` et au moins une modification. Pour un changement de zone incompatible, retirer d’abord l’affectation. L’archivage utilise `DELETE /parcels/42` et conserve le journal.
- `PATCH /parcels/42/status` reçoit `{"status":"collected"}` du livreur 7. Après vérification de l’affectation et de l’archivage, une répétition du même statut retourne le même état. Une valeur inconnue entraîne `422`, un saut d’étape `409`.

## 4. Suivre et rechercher

`GET /parcels/42/tracking` retourne un suivi limité aux étapes visibles. Les identifiants de livreur et les coordonnées des tiers sont exclus.

```json
{"parcel_id":42,"status":"collected","steps":[{"status":"created","changed_at":"2026-12-16T08:00:00Z"},{"status":"collected","changed_at":"2026-12-16T09:10:00Z"}]}
```

Exemple de liste filtrée pour le gestionnaire.

```http
GET /api/v1/parcels?status=collected&zone_id=3&destination_city=Safi&priority=normal&page=1&size=20&sort=created_at&direction=desc
```

Les filtres se cumulent par ET. Utiliser `parcel_id` pour un identifiant exact et `q` pour une recherche littérale dans la description sans distinction de casse. La recherche sans résultat retourne `200` et une liste vide, un détail inexistant retourne `404`.

Toutes les listes importantes suivent `{"items":[],"page":1,"size":20,"total":0}`. Le total dénombre les résultats visibles avant découpage. La première page vaut 1 et la taille va de 1 à 100. Trier par `id desc` par défaut. Les champs autorisés figurent dans OpenAPI, avec `id` comme second critère stable. Le journal strict d’un seul colis comporte au plus cinq lignes, toujours ordonnées.

## 5. Notifications internes

`GET /notifications` retourne toutes les notifications du seul expéditeur connecté. `GET /notifications?unread=true` conserve les non lues. La consultation ne change aucun état. `PATCH /notifications/89/read` sans corps conserve le premier horodatage via `COALESCE(read_at, now())` et filtre par identifiant **et** expéditeur.

```json
{"id":89,"parcel_id":42,"message":"Le colis 42 a été collecté.","created_at":"2026-12-16T09:10:00Z","read_at":"2026-12-16T09:15:00Z"}
```

## 6. Support client

`POST /chatbot` reçoit `{"question":"Que signifie en transit ?"}`. Après validation, le service interroge le modèle déjà déployé par HTTPX. Exemple de réponse `200` avec `{"answer":"Le colis est en cours de transport vers sa destination."}`.

Le client HTTP dédié traduit le contrat du fournisseur. Exemple compatible avec un fournisseur de chat REST, à confirmer avec l’URL et le nom du modèle retenus.

```json
{"model":"modele-configure","messages":[{"role":"user","content":"Que signifie en transit ?"}],"stream":false}
```

Pour cet exemple, lire `choices[0].message.content` et vérifier le texte avant de produire `ChatReply`. Le schéma public reste stable si le fournisseur change. Rejeter une question vide, une chaîne uniquement composée d’espaces ou plus de 1 000 caractères. Pour le suivi personnel, orienter vers la route protégée sans interroger le fournisseur. Les détails d’un colis ne sont jamais ajoutés au contexte de support.

## 7. Erreurs et tests

```json
{"code":"INVALID_TRANSITION","message":"Le colis doit être collecté avant son entrée en stock.","request_id":"req-demo-0042"}
```

| HTTP | Exemple de code | Traitement |
|---|---|---|
| 401 | UNAUTHORIZED, INVALID_CREDENTIALS, INVALID_TOKEN, EXPIRED_TOKEN, INACTIVE_USER | Identifiants invalides ou jeton absent, invalide ou expiré. En-tête `WWW-Authenticate: Bearer`. |
| 403 | FORBIDDEN | Action interdite à ce rôle. |
| 404 | NOT_FOUND | Objet absent, archivé ou hors du périmètre autorisé. |
| 409 | INVALID_TRANSITION, ZONE_MISMATCH, IN_USE | Conflit avec l’état courant, aucune écriture partielle. |
| 422 | VALIDATION_ERROR, INVALID_PASSWORD | Corps, filtre ou pagination invalide. Convertir aussi les erreurs de validation FastAPI dans cette enveloppe. |
| 500 | INTERNAL_ERROR | Erreur non anticipée, détails réservés aux journaux techniques. |
| 502, 503, 504 | AI_INVALID_RESPONSE, AI_UNAVAILABLE, AI_TIMEOUT | Réponse invalide, panne ou délai dépassé chez le fournisseur. |

Tester chaque opération avec un acteur admis et un acteur non admis. Vérifier le cloisonnement entre deux utilisateurs du même rôle, y compris dans les totaux. Les contrôles dépendant du rôle, les transitions et l’atomicité ne peuvent pas être exprimés entièrement dans OpenAPI.
