# AgenticSchema Backend (Django + DRF)

Multi-tenant REST API backing the AgenticSchema frontend. Row-level tenant
isolation, JWT auth (SimpleJWT, rotating refresh tokens), and a generic
JSON-document store for AI-generated tables. See inline docstrings in
`apps/tenants/mixins.py` and `apps/dynamicdata/models.py` for the two key
architecture decisions and their tradeoffs.

## Setup

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt   # includes requirements.txt + test tooling

cp .env.example .env
# edit .env: point DB_ENGINE/DB_NAME/DB_USER/... at a running Postgres or MySQL instance

python manage.py makemigrations   # billing + notifications apps are new — this generates their tables
python manage.py makemigrations tenants users builder dynamicdata billing notifications
python manage.py migrate
python manage.py createsuperuser        # optional, for /admin/
python manage.py seed_demo              # creates a demo tenant + login you can use immediately
python manage.py runserver
```

The API is served at `http://localhost:8000/api/v1/`, matching the
frontend's default `VITE_API_URL`.

## Running tests

```bash
pytest                        # full suite, sqlite in-memory, no external DB needed
pytest --cov=apps             # with coverage
pytest apps/dynamicdata -v    # a single app
```

`config/settings_test.py` swaps in sqlite + a fast password hasher so the
suite runs in seconds with zero setup, independent of whatever DB you run
in dev/prod.

## Project layout

```
apps/
  tenants/        Tenant + TenantMembership models, tenant-scoping mixin
  users/          Custom email-based User model
  authentication/ Login / refresh / logout / me / change-password / sessions
  builder/        Conversation, Message, GeneratedSchema/-Table + schema
                   generation, listing, editing, and regeneration endpoints
                   (services.py holds a deterministic placeholder "agent" —
                   swap this one function for a real LLM call)
  dynamicdata/     Generic CRUD for AI-generated tables (JSON-document
                   rows, not runtime DDL — see the module docstring)
  billing/        Invoice history + plan changes (no payment processor
                   wired in — see the module docstring for the swap-in point)
  notifications/  Per-user notification preferences
  core_utils/      Shared DRF exception handler
```

## API contract

All responses/requests are **camelCase on the wire**
(`djangorestframework-camel-case`), snake_case in Python. Endpoints:

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/auth/login/` | Email+password → tokens, user, tenant |
| POST | `/api/v1/auth/refresh/` | Rotate access (and refresh) token |
| POST | `/api/v1/auth/logout/` | Blacklist a refresh token |
| GET/PATCH | `/api/v1/auth/me/` | Current user + tenant / update profile name |
| POST | `/api/v1/security/change-password/` | Change password |
| GET | `/api/v1/security/sessions/` | List active (non-blacklisted) refresh tokens |
| DELETE | `/api/v1/security/sessions/:jti/` | Revoke a session |
| GET/PATCH | `/api/v1/tenants/`, `/api/v1/tenants/:id/` | Tenants the user belongs to |
| POST | `/api/v1/tenants/:id/switch/` | Switch active tenant |
| POST | `/api/v1/conversations/generate/` | Prompt → AI reply + generated schema |
| GET | `/api/v1/schemas/` | List the tenant's schemas |
| GET | `/api/v1/schemas/:id/` | Full schema detail with tables/columns |
| POST | `/api/v1/schemas/:id/deploy/` | Mark a schema deployed |
| POST | `/api/v1/schemas/:id/regenerate/` | Re-run generation from the original prompt |
| PATCH | `/api/v1/schemas/:id/tables/:tableId/` | Rename a table / edit its columns |
| GET | `/api/v1/dashboard/summary/` | Aggregate stats + recent systems |
| GET | `/api/v1/data/` | Registry of deployed tables (name, columns, row count) |
| GET/POST | `/api/v1/data/:table/` | List/create rows in a generated table |
| PATCH/DELETE | `/api/v1/data/:table/:id/` | Update/delete a row |
| GET | `/api/v1/billing/overview/` | Plan, usage, invoice history |
| POST | `/api/v1/billing/change-plan/` | Change plan tier (no payment processor wired in) |
| GET/PATCH | `/api/v1/settings/notifications/` | Per-user notification preferences |

Every tenant-scoped endpoint expects an `X-Tenant-ID` header (the
frontend's `api.ts` already sends this from the active tenant in
`authStore`); omitting it falls back to the user's default tenant.

## Known limitations / next steps

- `apps/builder/services.py` is a keyword-matching placeholder, not a real
  LLM call — swap `generate_schema_from_prompt` for an Anthropic API call
  returning the same `SchemaBlueprint` shape.
- `apps/billing` has no real payment processor — `change-plan` is a direct
  tier change, not a checkout flow. Wire Stripe (or similar) into
  `PlanChangeView` when you're ready to actually charge people.
- `apps/notifications` preferences are stored and returned correctly, but
  nothing actually *sends* an email or push notification yet based on
  them — that's a background-job piece (Celery + an email provider) that
  isn't in scope here.
- `dynamicdata` search is a Python-level substring match for DB portability;
  for real scale on Postgres, add a `GinIndex` on `DynamicRecord.data` and
  use `django.contrib.postgres.search` instead.
- No rate limiting configured yet on `/auth/login/` — add
  `django-ratelimit` or DRF throttling before this goes to production.
