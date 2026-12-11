# courses-api

Django 5 / DRF API for the course catalogue, cart, orders, payments, enrollments and
Practice Labs.

## Local setup

Requirements: Docker with Compose v2. Lab execution additionally requires privileged
Linux containers.

1. Create the local environment file and fill in the SSO values:

   ```sh
   cp .env.example .env.local
   ```

2. Start the API and database:

   ```sh
   docker compose up -d
   ```

   The API is available at `http://localhost:8080`.

3. Start the local Piston code-execution engine (required for Practice Labs):

   ```sh
   docker compose -f infrastructure/piston/docker-compose.yml up -d
   sh infrastructure/piston/install-runtimes.sh
   ```

   See [`infrastructure/piston/README.md`](infrastructure/piston/README.md) for ports,
   runtime versions and troubleshooting.

To stop the API stack:

```sh
docker compose down
```

## Tests

```sh
docker compose run --rm app sh -c "python manage.py test"
docker compose run --rm app sh -c "python manage.py test lab"
docker compose run --rm app sh -c "python manage.py test courses"
```

## Practice Labs

Lab endpoints live under `/api/lab/`. Execution is forwarded to Piston at `PISTON_URL`;
without a reachable Piston instance, the execute endpoint returns `502`.

The local Piston stack is self-contained and does not require the Digital-Readiness-Lab
repository. The required runtimes are Python `3.12.0`, PHP `8.2.3` and TypeScript `5.0.3`.

## Email

courses-api sends one email: the **enrolment confirmation** (receipt), in English, after a validated
payment creates enrolments (`enrollments/emails.py`, called by `PaymentService.fulfill_payment_success`).

- Recipient: `Order.user_email`, taken from the SSO token at checkout (`POST /api/orders/checkout/`).
- Content: the newly enrolled courses, each with a link to `<FRONTEND_URL>/course/<slug>/learn`, and a
  link to the dashboard.
- Sent once the database transaction is committed: never for a cancelled payment, never when no new
  enrolment was created.
- An SMTP failure is only logged: the payment and the enrolments are kept.

The SSO sends the other emails (address verification, password reset), with the same Brevo account:
see the SSO README.

### Provider: Brevo (SMTP)

In [app.brevo.com](https://app.brevo.com), account menu → **SMTP & API** → **SMTP** tab:

| Brevo value | GitHub secret |
|---|---|
| SMTP Server (`smtp-relay.brevo.com`) | `EMAIL_HOST` |
| Port (`587`, STARTTLS) | `EMAIL_PORT` |
| Login (`xxxxxx@smtp-brevo.com`) | `EMAIL_HOST_USER` |
| SMTP key (`xsmtpsib-…`, *Generate a new SMTP key*, shown only once) | `EMAIL_HOST_PASSWORD` |
| Sender, e.g. `Qavaa Ignite <no-reply@…>` | `DEFAULT_FROM_EMAIL` |

- The `DEFAULT_FROM_EMAIL` address must be a **verified sender** in Brevo
  (**Senders, Domains & Dedicated IPs** → **Senders**), otherwise Brevo rejects the email.
- GitHub secrets cannot be read back: for a new service, generate a new SMTP key in Brevo
  (several keys can coexist).
- `deploy.yml` uses port 587 with STARTTLS. Port 465 (`EMAIL_USE_SSL=true`) is supported by
  `settings.py` but not passed by `deploy.yml` yet.

### Production setup

```sh
gh secret set EMAIL_HOST -R teamqavaa/courses-api            # smtp-relay.brevo.com
gh secret set EMAIL_PORT -R teamqavaa/courses-api            # 587
gh secret set EMAIL_HOST_USER -R teamqavaa/courses-api
gh secret set EMAIL_HOST_PASSWORD -R teamqavaa/courses-api
gh secret set DEFAULT_FROM_EMAIL -R teamqavaa/courses-api
```

Secrets are passed to Cloud Run by `deploy.yml` (`env_vars`): **redeploy** after changing one (push to
`main` or re-run the workflow). `env_vars` of `google-github-actions/deploy-cloudrun` treats `\` as an
escape character and commas or line breaks as separators: a value containing them arrives corrupted.

`FRONTEND_URL` (links in the email) defaults to `https://learn2ignite.com`.

### Local development

Without `EMAIL_HOST`, Django writes emails to the container logs (`docker compose logs app`).

### Checking that it works

1. With a test account, buy a course (cart → checkout → **QAVAA** payment, validated instantly).
2. `GET /api/orders/<id>/` must show `status: PAID` and a `user_email`.
3. The email *You're enrolled in <course>* must arrive (check the spam folder).

### Troubleshooting

| Symptom | Likely cause |
|---|---|
| No email, `user_email` empty on the order | order created before this feature (filled in at `POST /api/payments/initiate/`) |
| No email, log *Échec de l'envoi de la confirmation d'inscription* | wrong SMTP credentials, revoked key or SMTP unreachable |
| Accepted by SMTP but never received | sender not verified in Brevo, or spam; see Brevo logs (*Transactional* → *Logs*) |
| Emails only in the logs in production | `EMAIL_HOST` empty: secrets missing or service not redeployed |

Errors are logged in the Cloud Run logs of the `contents-lab-api` service.

## Deployment

Pushing to `main` runs the Cloud Run deployment workflow. Production Piston is not
managed by Cloud Run: provide a private Piston endpoint through `PISTON_URL` in the
deployment environment.
