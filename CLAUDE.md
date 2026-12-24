# CLAUDE.md — courses-api (service Cloud Run `contents-lab-api`)

API Django 5 / DRF des cours Ignite : catalogue (`courses`, `modules`, `lessons`, `videos`, …),
panier, commandes, paiements et **inscriptions avec progression de lecture**.
Consommée par le front `contents-lab` (server actions, Bearer du SSO).

## Authentification

Les requêtes portent l'access token du SSO Qavaa (JWT RS256) en `Authorization: Bearer` ou dans le
cookie `access_token`. `core/sso.py` vérifie la signature via le JWKS du SSO (`SSO_ISSUER`,
`SSO_JWKS_URL`) ; `SSOAuthentication` fournit `request.user` (`SSOUser` : `id` = `sub`, `roles`).
Les utilisateurs ne sont pas stockés ici : les modèles gardent le `sub` (`user_id`, CharField).

Droits (`SSOUser`) :
- `is_admin` : rôle `admin`, `superadmin` ou `superuser`, **ou** claim `is_staff` / `is_superuser` à `true` ;
- `is_instructor` : rôle `instructor` (ou admin).

`OptionalSSOAuthentication` (catalogue) : un token absent, expiré ou invalide rend la requête
anonyme au lieu de la rejeter ; les écritures restent bloquées par les permissions.

## Gestion des cours (`courses/`, `core/permissions.py`)

Statuts d'un cours : `draft` → `review` (soumis par l'instructeur) → `published` (validé par un admin).

| Route | Règle |
|---|---|
| `GET /api/courses/`, `GET /api/courses/<slug>/` | public : cours `published` uniquement ; un instructeur voit aussi les siens, un admin tout |
| `GET /api/courses/search/?q=&limit=` | public : **recherche** dans les cours `published` (jamais de brouillon, même pour son auteur). Chaque mot doit apparaître dans le titre, sous-titre, description, `instructor_name`, catégorie, tag, module ou leçon publiés ; titre d'abord. `q` < 2 caractères → aucun résultat ; `limit` 20 par défaut, 50 max. Réponse `{query, count, results: [{id, slug, title, subtitle, level, language, thumbnail, instructor_name, category_details, average_rating, total_students, lessons_count}]}` |
| `GET /api/courses/manage/?status=&search=` | instructeur : ses cours ; admin : tous (403 pour un étudiant) — compteurs `modules_count`, `lessons_count` |
| `POST /api/courses/` | instructeur ou admin ; le cours appartient au `sub` du token (`user_id`) ; un instructeur ne peut pas créer en `published` (403) |
| `PATCH` / `DELETE /api/courses/<slug>/` | admin, ou instructeur propriétaire ; `DELETE` d'un cours déjà commandé → 409 |
| `POST /api/courses/<slug>/status/` `{status}` | propriétaire : `draft` ↔ `review` ; admin : tous les statuts |
| `POST/PATCH/DELETE /api/modules/`, `/api/lessons/`, `/api/videos/` | admin, ou instructeur propriétaire du cours parent (`CanManageCourses`, `ensure_can_edit_course`) |

Champs de la page détail (front `/courses/<slug>`) :
- `instructor_name` : nom affiché du formateur, copié du claim `name` du token à la création (lecture
  seule ; complété à la première modification par le propriétaire pour les anciens cours).
- `prerequisites`, `target_audience` : textes libres saisis dans « Manage courses ».
- `user_email` et `user_roles` ne sont renvoyés qu'au propriétaire du cours et aux admins
  (données personnelles du formateur masquées au public).

Pour protéger une nouvelle ressource rattachée à un cours : `permission_classes = [CanManageCourses]`
et `ensure_can_edit_course(request.user, course_of(objet))` dans `perform_create` / `perform_update`.

## Règles de publication (`courses/publishing.py`)

Un cours n'est **soumis** (`review`) ou **publié** que si : au moins un module visible (`is_published`), et
**chaque** module visible contient au moins une leçon visible. Les modules et leçons masqués ne comptent pas.

| Cas | Réponse |
|---|---|
| Création directe en `review` / `published` (le cours n'a encore aucun module) | `400 {"status": [NEW_COURSE_MESSAGE]}` |
| Passage à `review` / `published` (`POST …/status/` ou `PATCH` du cours) d'un cours incomplet | `400 {"status": [...]}` : *Add at least one module…* ou *Add a lesson first to these modules: …* (titres des modules vides) |
| Ré-enregistrement d'un cours déjà dans ce statut | pas de nouveau contrôle |
| Cours publié : nouveau module | enregistré **masqué** tant qu'il n'a pas de leçon |
| Cours publié : rendre visible un module vide | `400 {"is_published": ["Add a lesson first…"]}` |
| Cours publié : masquer, déplacer ou supprimer la dernière leçon visible d'un module visible | `400 {"detail": "… add a lesson first, or hide the module."}` |
| Cours publié : masquer ou supprimer son dernier module visible avec des leçons | `400 {"detail": "… or move the course back to draft."}` |

Côté apprenant, `learner_ready_filter()` remplace `status='published'` : catalogue (liste, détail), recherche,
favoris et inscription gratuite ne montrent que les cours publiés **complets**. Un cours publié incomplet
(créé avant ces règles) reste visible par son auteur et les admins ; `GET /api/courses/manage/` renvoie
`publish_issues` (liste vide = cours complet) pour l'afficher en avertissement.
Tests : `courses/tests_publishing.py` ; `add_published_lesson()` (`courses/tests.py`) donne une leçon aux cours
publiés des autres tests.

## Fichiers, règles de saisie et ordre du programme

- **Fichiers stockés en base** (`files/`, modèle `StoredFile`) : le disque de Cloud Run est éphémère.
  `files/services.py` : `validate_image` (JPEG/PNG/WebP/GIF vérifiés par Pillow, 2 MB, pas de SVG),
  `validate_document` (PDF, DOCX, XLSX, PPTX, ZIP, TXT, MD, CSV ; signature du contenu vérifiée ; 10 MB),
  `store_upload`, `file_url`. Servis publiquement par `GET /api/files/<uuid>/` (cache long, `nosniff`, CSP).
  Miniature d'un cours (`thumbnail` en multipart) et pièces jointes (`POST /api/resources/` avec `file`,
  rattachées à un cours, un module ou une **leçon**) pointent vers cette URL.
- **Vidéos** : liens **YouTube ou Vimeo** uniquement (`core/video_urls.py`, `parse_video_url`) pour
  `promo_video_url` et `/api/videos/` (fournisseur et identifiant déduits du lien).
- **Longueurs** : titre de cours 120, sous-titre 200, description 5000, prérequis / public 2000 ;
  module 120 / 2000 ; leçon 120 / 1000, contenu 50 000 ; ressource 120 / 500. Prix ≥ 0 (**0 = cours gratuit**).
- Leçon `ARTICLE` / `DOCUMENT` : `content` obligatoire.
- **Ordre** : `POST /api/modules/<id>/reorder-lessons/ {ids}` et `POST /api/courses/<slug>/reorder-modules/ {ids}`
  (liste complète, `core/ordering.py`, positions temporaires à cause des contraintes d'unicité).
- **Brouillons** : `CourseSerializer.to_representation` retire modules, leçons et ressources non publiés
  pour tout autre que l'auteur du cours ou un admin.
- **Cours gratuit** : `POST /api/courses/<slug>/enroll/` (connecté, cours publié, prix effectif 0) crée
  l'inscription sans panier ; `400 not_free` sinon.
- Ressources : écriture réservée à l'auteur du cours et aux admins (`CanManageCourses`, comme les modules).

## Gestion des labs (`lab/views/labs.py`, `core/permissions.py`)

Mêmes droits que les cours : `draft` → `review` (soumis par l'instructeur) → `published` (validé par un admin).
Auteur d'un lab : `user_id` (`sub`), `user_email`, `author_name` ; vide pour les labs importés du catalogue
(gérables par les admins seulement).

| Route | Règle |
|---|---|
| `GET /api/labs/`, `GET /api/labs/<slug ou uuid>/` | labs `published` ; un instructeur voit aussi les siens, un admin tout (`visible_labs`). `user_email` renvoyé à l'auteur et aux admins seulement |
| `GET /api/labs/manage/?status=&search=` | instructeur : ses labs ; admin : tous (403 pour un étudiant) ; `objectives_count` |
| `POST /api/labs/` | instructeur ou admin ; un instructeur ne crée pas en `published` (403) |
| `PATCH` / `DELETE /api/labs/<ref>/` | admin, ou instructeur auteur. `objectives` (facultatif) remplace les étapes : `id` connu = mise à jour, sans `id` = création, absente = supprimée. `DELETE` par un instructeur d'un lab commencé par des apprenants → 409 |
| `POST /api/labs/<ref>/status/` `{status}` | auteur : `draft` ↔ `review` ; admin : tous |
| `/api/sessions/<uuid>/…` | même visibilité : l'auteur et les admins peuvent pratiquer un brouillon |
| `GET/POST /api/sessions/<uuid>/` | `workspace` (JSON ≤ 500 Ko : code de chaque étape, statut des étapes, indices, étapes ouvertes) enregistré avec la session et renvoyé avec `completed_steps` ; vidé par `reset/` |

`manage` est un slug réservé (`lab/slugs.py`). `/api/skills/<slug>/labs/` reste limité aux labs publiés.

`POST /api/sessions/<uuid>/complete/` émet `activity_completed(sender=Lab, user_id, lab, score=None)` après avoir
marqué la session et `UserProgress` terminées (réponse inchangée : `200 {"ok": true}`). `uncomplete/` et `reset/`
n'émettent rien. ⚠ `complete/` **fait confiance au front** : il n'exige pas
que les vérifications des étapes soient réussies. Tests : `lab/tests/test_signal.py`, `enrollments/tests_lab_completion.py`.

**« Run tests »** (`lab/checks.py`) : `LabObjective.checks` = `[{name, expected, code?, stdin?, hint?}]` (10 au plus).
`code` est ajouté après celui de l'apprenant et seule sa sortie est comparée ; sans `code`, toute la sortie l'est.
`POST /api/sessions/<uuid>/check/ {objective_id, code}` → `{passed, total, results}` ; même limite que `execute/`
(10/min) ; Piston injoignable = `502`, jamais un test échoué. Les apprenants ne reçoivent que `checks_count`
(les réponses attendues sont dans `checks`, réservé à l'auteur et aux admins). `null` = jamais définies (complétées par
`seed_courses` pour les labs de démonstration), `[]` = aucune. Tests : `lab/tests/test_checks.py`.

## Accès aux labs et titres (`lab/views/common.py`, `lab/serializers.py`)

- Lab **rattaché à une leçon de cours** : visible (liste, détail, sessions, exécution) seulement par les inscrits
  d'un de ces cours, les instructeurs et les admins. Les autres reçoivent `403`
  `{detail, code: 'enrollment_required', course, course_title}` ; un lab sans leçon reste ouvert à tous.
- Lab **sans étape** accepté (libre pratique ; le front affiche une étape *Free practice*).
- **Titre unique** (casse et espaces ignorés) : `400 {"title": ["A lab with this title already exists. …"]}` ;
  un lab garde son propre titre.

## Types de leçon (`lessons/`)

`Lesson.lesson_type` est le **seul** discriminant du type de leçon (pas de champ `kind`) :

| `lesson_type` | Contenu | Champ utilisé |
|---|---|---|
| `VIDEO` (défaut, toutes les leçons existantes) | vidéo | table `Video` (`lesson.video`) |
| `ARTICLE`, `DOCUMENT` | texte | `content` (TextField, `''` par défaut) |
| `LAB` | lab pratique autonome (reste visible dans `/labs`) | `lab` (FK `lab.Lab`, nullable, `on_delete=PROTECT`, `related_name="lessons"`) |
| `QUIZ` | quiz | `quiz` (OneToOne `quizzes.Quiz`, nullable, `on_delete=SET_NULL`, `related_name="lesson"`) — **facultatif** : les leçons `QUIZ` antérieures n'en ont pas |

- `Lesson.clean()` et `LessonCreateUpdateSerializer.validate()` : une leçon `LAB` exige un `lab`, qui doit être
  **publié** quand on le (re)choisit (sinon 404 pour les apprenants) ; passer une leçon à un autre type retire son lab.
- Lecture (`LessonDetailSerializer`, donc aussi `GET /api/courses/<slug>/` via les modules) : `content`, `lab` (id),
  `lab_details {id, slug, title, language}` ou `null`.
- `DELETE /api/labs/<ref>/` d'un lab utilisé par une leçon → **409** (même pour un admin), au lieu de la
  `ProtectedError`.
- `quiz` en écriture : seulement un quiz que l'utilisateur peut gérer et qui n'est rattaché à aucune autre leçon
  (400 sinon) ; retiré si la leçon change de type. Lecture : `quiz` (id).
- Tests : `lessons/tests_kinds.py`, `quizzes/tests.py` (`LessonQuizLinkTests`).
- Seed (`seed_courses`, lancé aussi **à chaque déploiement**) : `courses/seed_labs.py` crée 4 labs publiés de
  3 étapes (un par cours de démo) et une leçon `LAB` qui les rattache. Lab et étapes créés **seulement s'ils
  n'existent pas** (slug) : une modification faite dans l'admin ou *Manage labs* n'est jamais écrasée.
  `courses/seed_quizzes.py` ajoute un QCM par cours (choix unique, multiples, vrai/faux ; pas de code), leçon `QUIZ`
  placée après la leçon `LAB`. Quiz créé une seule fois, retrouvé par `created_by = "seed:<clé>"` : tentatives
  et modifications de l'éditeur conservées alors que les leçons sont recréées à chaque seed.
  Tests : `courses/test_seed_courses.py`.

## Quiz (`quizzes/`)

Modèles : `Quiz` (`title`, `description`, `pass_score` % défaut 70, `max_attempts` et `time_limit_min` nullables,
`shuffle`, `created_by` = sub), `Question` (`type` ∈ `single`, `multiple`, `true_false`, `short`, `code` ;
`statement`, `points`, `order`, `explanation`, et pour le code `language`, `starter_code`, `tests`
`[{stdin, expected}]`), `Choice` (`text`, `is_correct`, `order`), `QuizAttempt` (`user_id`, `started_at`,
`submitted_at`, `score` %, `passed`, `answers`, `details`). Admin Django pour les trois.

Droits (`quizzes/permissions.py`) : **gérer** = admin, auteur, ou instructeur propriétaire du cours de la leçon
liée ; **passer** = inscrit non suspendu au cours de la leçon liée, ou gestionnaire (aperçu). Quiz sans leçon :
gestionnaires seulement.

| Route | Règle |
|---|---|
| `GET /api/quizzes/<id>/` | quiz, questions (choix seulement pour `single`/`multiple`/`true_false`, mélangés de façon stable par utilisateur si `shuffle`), `lesson {id, title, course_slug}`, `my_attempts {count, remaining, best_score, passed, in_progress, last_submitted_id}`. **Jamais** `is_correct`, `tests`, `explanation` ni réponses acceptées |
| `POST /api/quizzes/<id>/attempts/` | `201` nouvelle tentative, `200` tentative en cours non expirée (un rechargement ne consomme pas d'essai), `403` au-delà de `max_attempts` (les tentatives expirées comptent) |
| `GET /api/quiz-attempts/<id>/` | propriétaire (404 sinon) ; `score`, `passed`, `answers`, `details` seulement après soumission ; `deadline` si limite de temps |
| `POST /api/quiz-attempts/<id>/submit/` `{answers: {<question_id>: choix \| [choix] \| texte \| code}}` | propriétaire ; `409` si déjà soumise ; hors délai (+30 s de tolérance) → score 0, `details: [{expired: true}]` ; réussite → `activity_completed(sender=Quiz, user_id, quiz, score)` |
| `GET/POST /api/quizzes/manage/`, `GET/PATCH/DELETE /api/quizzes/manage/<id>/` | gestionnaires ; écriture imbriquée de `questions` et `choices` (id connu = mise à jour, sans id = création, absent = supprimé). `DELETE` par un instructeur d'un quiz passé par d'autres → 409 |

Correction (`quizzes/services.py`) : `single`/`true_false` = bon choix ; `multiple` = **tout ou rien** ; `short` =
égalité sans casse ni espaces superflus avec une réponse acceptée (`Choice.is_correct`) ; `code` = points ×
tests réussis / tests (10 tests max, sortie standard sans espaces de fin = `expected`), exécuté par
**`lab/piston.py` → `run_code(language, code, stdin)`** (appel direct de Piston, timeout, runtimes Python 3.12.0,
PHP 8.2.3, TypeScript 5.0.3 ; Piston injoignable = test échoué, pas d'erreur 500). Score = points obtenus / total.
Tests : `quizzes/tests.py` (Piston simulé en patchant `quizzes.services.run_code`).

## Inscriptions et progression (`enrollments/`)

Modèles :
- `Enrollment` (`user_id`, `course`, `order`, `progress_percentage`, `status`, `last_accessed_at`).
- `LessonProgress` (`enrollment`, `lesson`, `position_seconds`, `is_completed`, `completed_at`),
  unique par (inscription, leçon).

Règles (`enrollments/services.py`) :
- leçons comptées = leçons publiées de modules publiés du cours ;
- `progress_percentage` = leçons terminées / leçons comptées × 100, recalculé à chaque enregistrement ;
- marquer une leçon terminée est idempotent ; `position_seconds` absent = position conservée ;
- les inscriptions `suspended` sont exclues.

Endpoints (authentification SSO obligatoire, uniquement les inscriptions du `sub` du token) :

| Route | Réponse |
|---|---|
| `GET /api/enrollments/` | inscriptions triées par dernier accès : `progress_percentage`, `total_lessons`, `completed_lessons`, `total_duration_minutes`, `completed_lesson_ids`, `last_lesson {id, slug, title, position_seconds}`, `course {id, slug, title, thumbnail, category {name, slug}, …}` |
| `GET /api/enrollments/<slug du cours>/` | une inscription (404 si non inscrit) |
| `POST /api/enrollments/<slug>/progress/` | corps `{lesson_id, position_seconds?, completed?}` → `{lesson_progress, enrollment}` ; 400 si la leçon n'appartient pas au cours, 404 si non inscrit |
| `GET /api/enrollments/stats/?days=7` | `enrolled_courses`, `completed_courses`, `in_progress_courses`, `completed_lessons`, `learning_minutes`, `average_progress`, `activity [{date, lessons_completed, minutes}]` (1 à 90 jours) |

`GET /api/courses/my-enrollments/` (liste des cours inscrits, format catalogue) reste disponible.

## Email de confirmation d'inscription (`enrollments/emails.py`)

`PaymentService.fulfill_payment_success` envoie **un** email (anglais) listant les cours nouvellement inscrits,
avec un lien `<FRONTEND_URL>/course/<slug>/learn` par cours, via `transaction.on_commit` (jamais si la transaction
est annulée ; rien si aucune inscription nouvelle). Destinataire : `Order.user_email`, renseigné au checkout
depuis le token (`CheckoutService.create_order_from_cart(cart, user_email, user_role)`) et complété à
`POST /api/payments/initiate/` pour les anciennes commandes. Sans email : avertissement dans les logs. Échec SMTP :
journalisé, paiement et inscriptions conservés.

Version texte + HTML à la charte Ignite (`enrollments/templates/emails/`, même base que le SSO ; logo
`<FRONTEND_URL>/email-logo.png` servi par contents-lab). Reçu indispensable : pas de lien de désabonnement.

Configuration (comme le SSO) : `EMAIL_HOST`, `EMAIL_PORT` (587), `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`,
`DEFAULT_FROM_EMAIL` — secrets GitHub (Brevo) passés par `deploy.yml` ; `EMAIL_USE_SSL`/`EMAIL_USE_TLS` sont lus par
`settings.py` mais pas encore transmis (port 587 STARTTLS) ; sans `EMAIL_HOST`, backend console.
`FRONTEND_URL` (défaut `https://learn2ignite.com`). Tests : `enrollments/tests_emails.py`.
Procédure complète (valeurs Brevo, secrets, vérification, dépannage) : [README](README.md#email).

## Paiement : double clic, refus, annulation (`payments/services.py`)

- `PaymentService.initiate_payment` verrouille la commande (`select_for_update`) : deux requêtes simultanées
  (double clic sur *Pay*) sont traitées l'une après l'autre. Commande déjà `PAID` → `OrderAlreadyPaid` →
  `POST /api/payments/initiate/` répond **`409 {detail, code: "already_paid"}`** (le front affiche la confirmation).
  `CANCELLED` / `REFUNDED` → `400`. `FAILED` (refusé / annulé chez le prestataire) → repasse en `PENDING`, nouvel essai possible.
- Le statut est vérifié sous verrou dans le service, pas dans `InitiatePaymentSerializer` (qui ne vérifie que l'appartenance).
- `fulfill_payment_success` verrouille le `Payment` : une notification rejouée ne valide qu'une fois.
  Contrainte `unique_user_course_enrollment` : jamais deux inscriptions au même cours.
- Tests : `payments/tests.py` (dont `ConcurrentPayClickTests`, deux threads sur Postgres).
- L'email de confirmation (`enrollments/emails.py`) contient le numéro de commande, le montant payé et la
  politique de remboursement (30 jours, `support@learn2ignite.com`, `<FRONTEND_URL>/refund-policy`).
- ⚠ `PaymentWebhookAPIView` (`/api/payments/webhook/<provider>/`) n'a **aucune vérification de signature** :
  à sécuriser avant d'activer un vrai prestataire.

## Favoris (`favorites/`)

Cœur des cartes de cours de contents-lab (`/courses`). Modèle `Favorite` (`user_id` = sub SSO, `course`,
unique par couple). Authentification `SSOAuthentication` obligatoire ; seuls les favoris de l'utilisateur du token.

| Route | Réponse |
|---|---|
| `GET /api/favorites/` | `[{course_id, course_slug, created_at}]`, cours publiés uniquement, plus récents d'abord |
| `POST /api/favorites/` `{course_id}` | `201` ajouté, `200` s'il y était déjà ; `404` si le cours n'existe pas ou n'est pas publié |
| `DELETE /api/favorites/<course_id>/` | `204`, même si le cours n'était pas en favori |

Tests : `favorites/tests.py`.

### Activités réussies → progression (`core/signals.py`, `enrollments/receivers.py`)

Signaux (aucun import croisé : `lab/` et `quizzes/` émettent, `enrollments/` écoute, branché dans
`EnrollmentsConfig.ready()`) :

| Signal | Émis par | Arguments | Effet |
|---|---|---|---|
| `activity_completed` | réussite d'un lab ou d'un quiz | `user_id`, `lab` ou `quiz`, `score` | leçons qui référencent l'activité marquées terminées dans les cours où l'utilisateur est inscrit (hors `suspended`) |
| `enrollments_created` | `PaymentService.fulfill_payment_success` après son `bulk_create` | `enrollments` | rattrapage (ci-dessous), car `bulk_create` n'émet pas `post_save` |
| `post_save(Enrollment, created=True)` | toute autre création d'inscription | — | rattrapage |

Rattrapage : à l'inscription, les leçons `LAB` du cours dont le lab est déjà `COMPLETED` dans `lab.UserProgress`
sont marquées terminées. Tout passe par `services.record_lesson_progress(…, completed=True)` (idempotent,
`completed_at` conservé, `progress_percentage` recalculé). Annuler (`uncomplete/`) ou réinitialiser (`reset/`)
un lab **ne** dé-marque **pas** la leçon. Effet de bord connu : la leçon marquée devient la `last_lesson`
(reprise) de l'inscription, puisque celle-ci est la dernière `LessonProgress` modifiée.
Tests : `enrollments/tests_activity.py`.

## Langue

Messages renvoyés aux utilisateurs (`detail`, validations, permissions) **en anglais**, comme l'interface de
contents-lab ; `LANGUAGE_CODE = 'en-us'` (messages par défaut de Django/DRF en anglais). Commentaires et logs en français.
`contents-lab/components/courses/AddToCartButton.tsx` reconnaît « already enrolled » / « already in your cart ».

## Commandes

```bash
docker compose up                                                   # API sur :8080
docker compose run --rm app sh -c "python manage.py test"           # tests
docker compose run --rm app sh -c "python manage.py test enrollments"
docker compose run --rm app sh -c "python manage.py test courses"      # gestion des cours et droits
docker compose run --rm app sh -c "python manage.py makemigrations"
```

Tests d'API authentifiés : réutiliser `make_token()` / `FakeSigningKey` de `core/tests.py` et patcher
`core.sso._jwks_client.get_signing_key_from_jwt`.

Sans Docker : `app/test_settings.py` (SQLite) dans un virtualenv avec `requirements.txt` (sans `psycopg2`) :
`cd app && python manage.py test --settings=test_settings`.

## Exécution de code locale (Piston)

Les endpoints `/api/lab/` délèguent l'exécution à Piston via `PISTON_URL`. Le stack local
est autonome dans `infrastructure/piston/` (aucune dépendance à Digital-Readiness-Lab) :

```bash
docker compose -f infrastructure/piston/docker-compose.yml up -d
sh infrastructure/piston/install-runtimes.sh
```

Runtimes requis : Python `3.12.0`, PHP `8.2.3`, TypeScript `5.0.3`. Voir
`infrastructure/piston/README.md` pour les ports et le dépannage. Sans Piston joignable,
l'endpoint d'exécution renvoie `502`.

Déploiement (`.github/workflows/deploy.yml`, push sur `main`) : build → job Cloud Run
`migrate` + seeds → service Cloud Run. La production doit fournir un Piston privé via
`PISTON_URL` ; Cloud Run n'héberge pas Piston.
