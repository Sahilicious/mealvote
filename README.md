# MealVote

MealVote is a full-stack smart canteen meal planning and demand management system, with a Django REST API, PostgreSQL, and a React/TypeScript frontend.

## Architecture

- `backend/` is an independent Django project. `config/` holds application configuration and routes; `health/` contains the public API health check.
- `frontend/` is an independent Vite React application. Its page is composed in React and styled with Tailwind CSS. Axios and React Router are included for future API and page work.
- PostgreSQL runs as a locally installed service. Django reads credentials and allowed origins from environment variables.
- Canteen QR images are generated on request by the Django API; only the canteen's existing stable numeric ID is used in the public URL.
- Swagger UI is served by Django at `/api/docs/` and the OpenAPI schema at `/api/schema/`.

## Prerequisites

- Python 3.11 or newer
- Node.js 20.19+ or 22.12+ and npm
- PostgreSQL 14 or newer, installed and running locally

## Local setup

Run commands from the repository root unless noted otherwise.

1. Copy `.env.example` to `.env`, then set your local database password and a Django secret key. Ensure the database host and port match your PostgreSQL installation. This setup uses port `2003`. `FRONTEND_BASE_URL` defaults to `http://localhost:5173` for local development; set it to the deployed frontend's canonical HTTPS origin in production before generating or printing QR codes. Keep this as a backend environment variable, not a `VITE_` variable.
2. Create a PostgreSQL user and database. From `psql` as a PostgreSQL administrator, run:

   ```sh
   CREATE USER mealvote WITH PASSWORD 'your-local-password';
   CREATE DATABASE mealvote OWNER mealvote;
   ```

   Use the same password in `.env` as in the `CREATE USER` statement. If you already have a database and user, keep those and set the matching values in `.env`.

3. Install backend dependencies and migrate the database (PowerShell commands):

   ```sh
   cd backend
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   py manage.py migrate
   py manage.py runserver
   ```

   If PowerShell blocks activation, run the venv's Python directly:

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe manage.py migrate
   .\.venv\Scripts\python.exe manage.py runserver
   ```

   The API listens at `http://localhost:8000`. Health check: `GET http://localhost:8000/api/v1/health/`.

4. In a second terminal, install and run the frontend:

   ```sh
   cd frontend
   npm ci
   npm run dev
   ```

   Open `http://localhost:5173`.

   Vite reads frontend variables from `frontend/.env.local`. From the `frontend/` directory, run `Copy-Item .env.example .env.local` in PowerShell (or copy the file in your editor), then set `VITE_API_BASE_URL` to the Django API root (default `http://localhost:8000/api/v1`). This value is public configuration; never put database credentials, Django secrets, or other private values in a `VITE_` variable.

## Frontend workflows

- Customers can register and sign in, browse and search active canteens, view published menus, vote or change their vote before the API deadline, and see aggregate results when the API permits. After a meal date, they can submit or edit their own feedback.
- Canteen owners can manage their canteens, assign or remove chefs, create and edit draft menus, publish them, and review vote results and paginated feedback.
- Chefs can view their assigned canteens, published menus, aggregate results, and feedback. Platform administrators get the canteen management workspace exposed by existing backend routes.
- Every active canteen has a stable QR code that opens `/canteens/{canteen_id}` on the configured frontend. Owners can view and download the PNG from the canteen workspace. The QR image is generated dynamically and is not stored in PostgreSQL. The public page shows active canteen details and published menus; customers sign in to vote.
- JWT access tokens are attached to API requests. When a request receives `401`, the frontend uses the rotating refresh endpoint and retries once; logout submits the refresh token for backend blacklisting.

The backend currently has no dish catalogue or chef directory API. Menu forms therefore accept existing dish IDs, and chef assignment accepts a chef's user ID; those records must already exist. Backend permissions and validation remain authoritative. JWTs are held in browser session storage and removed when the tab session ends; JavaScript-accessible storage still depends on preventing cross-site scripting.

## Demo data

After PostgreSQL is running and migrations are applied, run the additive seed command from `backend/`:

```powershell
cd backend
.\.venv\Scripts\python.exe manage.py seed_demo_data
```

If your virtual environment is activated, `python manage.py seed_demo_data` is equivalent. The command creates platform, owner, chef, and customer accounts; five canteens (four active); memberships; 25 dishes; current, future, draft, and historical menus; votes including a changed vote, clear winner, tie, and no-votes menu; and historical feedback. It prints created/already-present counts and account/dish IDs. Use the printed dish IDs in the owner menu form and chef user IDs when assigning chefs.

Demo accounts all use the local-only password `MealVoteDemo2026!`:

| Role | Login email |
| --- | --- |
| Platform admin | `platform-admin@mealvote.test` |
| Canteen owners | `owner1@mealvote.test` through `owner5@mealvote.test` |
| Chefs | `chef1@mealvote.test` through `chef5@mealvote.test` |
| Customers | `customer1@mealvote.test` through `customer8@mealvote.test` |

In the frontend, sign in as a customer to browse active canteens, select an open menu, and vote (customer 8 is left without an existing vote on the sample menus). Use an owner account to manage its canteen, view members, edit the draft menu, publish it, review results, and read feedback. Use a chef account to see its assigned-canteen results and feedback. The platform account can access the existing platform-level canteen APIs.

The command is deliberately additive and has no `--reset-demo` option. The schema has no reliable demo marker, so deleting by email, canteen name, or relationships could remove records later edited by users. Existing records are preserved; an existing account with one of these demo emails is not assigned a new password. The documented password is therefore guaranteed only for accounts created by the command.

Demo seeding defaults to enabled only when `DJANGO_DEBUG=true`. In production, `MEALVOTE_ALLOW_DEMO_SEED` defaults to false and the command refuses to create known-password demo accounts.

## API endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/health/` | Public service health check |
| POST | `/api/v1/auth/register/` | Register a customer account |
| POST | `/api/v1/auth/login/` | Log in with email and password; returns access, refresh, and user profile |
| POST | `/api/v1/auth/token/` | Backward-compatible alias for login |
| POST | `/api/v1/auth/token/refresh/` | Refresh an access token (rotates and blacklists the old refresh token) |
| POST | `/api/v1/auth/logout/` | Blacklist the submitted refresh token |
| GET/PATCH | `/api/v1/auth/profile/` | Read or update the authenticated user's full name |
| POST | `/api/v1/auth/change-password/` | Change password after confirming the current password |
| GET/POST | `/api/v1/canteens/` | List visible canteens or create one as an owner/admin |
| GET/PUT/PATCH | `/api/v1/canteens/{id}/` | View or update an accessible canteen |
| PATCH | `/api/v1/canteens/{id}/status/` | Activate or deactivate an owned canteen |
| POST | `/api/v1/canteens/{id}/chefs/` | Assign an active chef using `chef_id` |
| DELETE | `/api/v1/canteens/{id}/chefs/{chef_id}/` | Remove an assigned chef |
| GET | `/api/v1/canteens/{id}/members/` | List paginated canteen memberships (owner/admin) |
| GET | `/api/v1/canteens/{id}/qr/` | Generate an active canteen's QR image and public URL (owner/admin) |
| GET | `/api/v1/canteens/{id}/analytics/` | Aggregate demand, voting, winner, and rating analytics for an owned/assigned canteen or platform admin |
| GET | `/api/v1/public/canteens/{id}/` | Public details for an active canteen (does not expose owner account details) |
| GET | `/api/v1/public/canteens/{id}/menus/` | Paginated published menus for an active canteen; accepts `?date=YYYY-MM-DD` |
| GET/POST | `/api/v1/canteens/{id}/menus/` | List menus or create a four-dish draft menu |
| GET/PATCH/DELETE | `/api/v1/menus/{id}/` | View, update a draft, or delete a permitted menu |
| POST | `/api/v1/menus/{id}/publish/` | Publish a draft menu for voting |
| POST | `/api/v1/menus/{id}/votes/` | Cast or change the authenticated customer's vote |
| GET | `/api/v1/menus/{id}/votes/me/` | Retrieve only the authenticated customer's vote |
| GET | `/api/v1/menus/{id}/votes/results/` | View aggregate option totals when permitted |
| GET | `/api/v1/chef/menus/results/` | Paginated assigned-canteen results for chefs; filter with `?date=YYYY-MM-DD` and `?canteen_id={id}` |
| POST/PATCH | `/api/v1/menus/{id}/feedback/` | Submit feedback for the dish voted for, or edit the customer's existing feedback |
| GET | `/api/v1/menus/{id}/feedback/me/` | Retrieve only the authenticated customer's feedback |
| GET | `/api/v1/canteens/{id}/feedback/` | Paginated feedback for an owned/assigned canteen; filter by `date` and `rating` |
| GET | `/api/schema/` | OpenAPI schema |
| GET | `/api/docs/` | Swagger UI |

## Demand estimation and analytics

Owners, assigned chefs, and platform administrators can open the **Demand & meal analytics** section for an authorized canteen in their dashboard. The endpoint is `GET /api/v1/canteens/{id}/analytics/`. It accepts optional `start_date`, `end_date`, `dish_id`, and `menu_id` query parameters. The default date window covers the previous 90 days through the next 30 days; date windows are capped at 367 calendar days.

The API aggregates only existing records: vote rows grouped by menu option, completed published menu dates, winner outcomes derived from those votes, and `MealFeedback` ratings. It never returns customer vote rows, names, or email addresses. A completed historical menu has a published status, a voting deadline that has passed, and a meal date that is today or earlier. Historical vote trends include zero-vote menus. Average voting participation means average submitted votes per completed menu, including menus with zero votes; it is not a count of attendees.

For each upcoming published menu within 30 days, the baseline estimates expected votes for each option. It uses up to 180 days of earlier published menu-option vote counts, including zero-vote options. Each historical observation is weighted by recency with a 60-day half-life. The same-dish weighted mean is smoothed toward a prior of three pseudo-observations: the same category on the same weekday when available, otherwise the canteen's same-weekday average, otherwise the canteen's all-days history. With no available history the estimate is zero and confidence is `none`. Confidence is `medium` after at least 3 same-dish observations and `high` after at least 10; otherwise it is `low` when a historical prior exists. `estimate_vs_actual` retrospectively applies this same formula to up to the latest 30 completed menus, using only menu dates strictly before each target date.

These are independent option-level voting-interest estimates. Their sum is not guaranteed turnout, confirmed attendance, servings, inventory demand, or food quantity. The product currently collects no attendance, sales, inventory, or waste data. Small or changing customer populations, menu availability, and sparse histories can make estimates weak; compare the confidence and sample counts before using them. More useful planning accuracy would require collecting actual meals served or sales and evaluating forecasts over time without using later observations.

Example request:

```http
GET /api/v1/canteens/12/analytics/?start_date=2026-10-01&end_date=2026-12-28&dish_id=34
Authorization: Bearer <access-token>
```

The response contains `historical_votes_by_date`, `popular_dishes`, `recent_option_distribution`, average voting participation, winner trends, customer satisfaction, `demand_estimates`, and `estimate_vs_actual`. A demand item includes per-option `estimated_votes`, same-dish and prior sample counts, prior source, confidence, and an explanation. The owner dashboard displays analytics for the selected canteen; the chef dashboard displays analytics for the currently selected assigned canteen. Both include date-range controls and render empty/loading/error states.

## Data model

The `meals` Django app owns the domain models. A `User` can own multiple `Canteen` records and can join canteens through `CanteenMembership` (one membership per user/canteen). Each canteen has one `DailyMenu` per date. A menu has four `MenuOption` rows, each linking a `Dish`; a `Vote` belongs to one menu, one of its options, and one customer. `MealFeedback` links a customer, dish, and canteen for a meal date.

The database enforces uniqueness for email, membership, menu date, menu dish/order, one vote per customer/menu, and one feedback per customer/dish/date. Check constraints bound menu option positions to 1–4 and ratings to 1–5. PostgreSQL deferred triggers enforce exactly four options when a transaction commits; a vote trigger verifies option/menu consistency and the voting deadline. Create a menu and its four options in one transaction.

## Authentication and authorization

Registration always creates a `customer`; attempts to supply `role`, `is_staff`, or other privileged fields are rejected. Roles are `platform_admin`, `canteen_owner`, `chef`, and `customer`, stored on the backend user record. JWT permissions read that authenticated user role from the database and do not use a role supplied by the frontend. Canteen-owner permissions check the canteen's owner; chef permissions check for a `CanteenMembership` with the `chef` role. List endpoints must use `filter_canteen_queryset` (or equivalent queryset filtering) as object permissions alone do not scope list results.

Logout blacklists the provided refresh token. Existing access tokens are stateless and remain usable until their 30-minute expiry; changing a password blacklists all outstanding refresh tokens.

Daily menus are created as drafts with exactly four distinct dish IDs in the `options` array. Owners may update or delete only their draft menus; publishing changes the existing status to `open`. Customers see only `open` or `closed` menus for active canteens, while assigned chefs can view menus for their canteens. Menu lists accept an optional `?date=YYYY-MM-DD` filter and are ordered by date and ID.

Voting accepts `menu_option_id`. A customer's vote is created once and subsequent submissions update that same vote before the deadline. The database's unique customer/menu constraint and a transaction that locks the menu prevent concurrent requests from creating duplicate votes. Individual votes are only returned through the authenticated customer's `/votes/me/` endpoint. Results contain aggregate counts only; customers can view them after the voting deadline, while the canteen owner, assigned chefs, and platform administrators can view them for published menus. Results include the total and per-option counts, voting state, and winner outcome (`winner`, `tie`, or `no_votes`). Tied options are returned in display order. The chef results dashboard only includes menus for assigned canteens (or all published menus for platform administrators) and supports date and authorized canteen filters.

Meal feedback is accepted only for a published menu after its meal date and only for the dish the customer voted for. Customers can retrieve and edit their own feedback; owners, assigned chefs, and platform administrators can list feedback for their permitted canteens. Feedback responses omit customer identity and email. Lists are paginated and ordered by meal date and ID, and accept optional `date` and `rating` filters. The existing database constraint permits one feedback row per customer, dish, and meal date, which also prevents duplicate feedback for the same menu option.

Run the model tests from `backend/` with `pytest`. The PostgreSQL user used by the test runner needs permission to create the temporary `test_mealvote` database. For local development, a PostgreSQL administrator can grant it with `ALTER ROLE mealvote CREATEDB;`; revoke it after testing with `ALTER ROLE mealvote NOCREATEDB;`. Alternatively, have the administrator create `test_mealvote` owned by `mealvote`, then run `pytest --reuse-db`.

## Configuration

`.env.example` lists the local settings. Copy it to `.env`; `.env` is ignored by Git. Never commit `.env` or place backend secrets in Vite variables. `frontend/.env.example` is for local Vite configuration; deployed frontend builds need `VITE_API_BASE_URL` set at build time.

| Variable | Purpose | Production guidance |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | Django signing and cryptographic secret | Generate a unique high-entropy secret and store it in the backend host's secret manager. |
| `DJANGO_DEBUG` | Django debug mode | Set `false`. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated API hostnames | List only the backend's public hostnames, without schemes. |
| `DJANGO_CORS_ALLOWED_ORIGINS` | Allowed browser frontend origins | Set the exact HTTPS frontend origin(s). |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Trusted origins for Django admin/session forms | Set trusted HTTPS origins where cross-origin admin access is needed. |
| `DJANGO_TRUST_PROXY_SSL_HEADER` | Trust `X-Forwarded-Proto` from TLS proxy | Enable only when the hosting proxy overwrites the header and direct proxy bypass is blocked. |
| `DJANGO_SECURE_SSL_REDIRECT`, `DJANGO_SESSION_COOKIE_SECURE`, `DJANGO_CSRF_COOKIE_SECURE`, `DJANGO_SECURE_HSTS_SECONDS` | HTTPS and browser security headers/cookies | Secure defaults are enabled when `DJANGO_DEBUG=false`; keep them enabled behind a correctly configured TLS proxy. |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT` | PostgreSQL connection | Use managed database credentials and private networking where available. |
| `POSTGRES_SSLMODE` | PostgreSQL TLS mode | Defaults to `require` outside debug mode. |
| `FRONTEND_BASE_URL` | Canonical frontend origin used in QR URLs | Set the deployed HTTPS origin. QR links use this value and a stable canteen ID. |
| `VITE_API_BASE_URL` | Public API root embedded in the frontend build | Set to `https://<backend-host>/api/v1`; the production build rejects missing or localhost URLs. |
| `MEALVOTE_ALLOW_DEMO_SEED` | Permit creating known-password demo data | Leave false in production. |
| `DRF_LOGIN_RATE`, `DRF_REGISTRATION_RATE` | Anonymous authentication throttling limits | Defaults to 10 logins/minute and 20 registrations/hour per client IP when production throttling is enabled. |

Authentication throttling is enabled when `DJANGO_DEBUG=false`. It uses Django REST Framework's cache backend. The default local-memory cache does not share counters across Gunicorn worker processes; configure a shared cache or enforce equivalent gateway limits when running multiple workers.

## Screenshots

There are no screenshots committed yet. To add them, create `docs/screenshots/`, capture the customer, owner, chef, and public canteen pages at desktop and mobile widths, and embed them here with relative Markdown image links. Do not include real customer names, email addresses, access tokens, or private canteen data in screenshots.

## Tests and production build

Run backend checks from `backend/`:

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py spectacular --validate --file openapi.yml
.\.venv\Scripts\python.exe -m pytest --reuse-db
```

The database role must be able to use the existing `test_mealvote` database. To create it the first time, a PostgreSQL administrator must grant `CREATEDB` temporarily or create the test database owned by the app role. There is no frontend test framework configured; do not treat the production build as an automated UI test.

Build the frontend from `frontend/` after setting its production API variable:

```powershell
$env:VITE_API_BASE_URL = "https://api.example.com/api/v1"
npm ci
npm run build
```

The static output is `frontend/dist/`. Verify the API URL before deploying; Vite rejects missing, HTTP, and localhost URLs in production mode.

## Deployment

The repository does not create cloud resources. A practical small deployment uses a managed PostgreSQL database, one Django WSGI web service, and a static frontend host. No Docker deployment is required. The existing `docker-compose.yml` is optional local PostgreSQL convenience only; it now requires an explicit `POSTGRES_PASSWORD` and is not a production deployment recipe.

1. Provision PostgreSQL with TLS and private connectivity. Configure `POSTGRES_*`, `POSTGRES_SSLMODE=require`, and a conservative `POSTGRES_CONN_MAX_AGE` in the backend service.
2. Configure the backend service root directory as `backend/`. Install with `pip install -r requirements.txt`. Before release, run `python manage.py check --deploy`, `python manage.py migrate`, and `python manage.py collectstatic --noinput`. Start the web process with `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`. WhiteNoise serves Django admin static assets; user uploads are not currently exposed by an API.
3. Set backend environment variables: a unique `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=false`, exact `DJANGO_ALLOWED_HOSTS`, the HTTPS frontend origin in `DJANGO_CORS_ALLOWED_ORIGINS` and `DJANGO_CSRF_TRUSTED_ORIGINS`, the canonical HTTPS `FRONTEND_BASE_URL`, managed PostgreSQL credentials, and `POSTGRES_SSLMODE=require`. Configure `DJANGO_TRUST_PROXY_SSL_HEADER=true` only for a trusted TLS-terminating proxy that overwrites `X-Forwarded-Proto`. Keep `MEALVOTE_ALLOW_DEMO_SEED=false`. `python manage.py check --deploy` requires a strong secret; generate one with `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`. Set HSTS include-subdomains/preload only if every affected subdomain is HTTPS-ready.
4. Configure the static frontend service root as `frontend/`, install with `npm ci`, set build-time `VITE_API_BASE_URL=https://<backend-host>/api/v1`, run `npm run build`, and publish `dist/`. Set the backend CORS/CSRF origins and `FRONTEND_BASE_URL` to the actual frontend domain. HTTPS and DNS must be active before enabling HSTS or printing permanent QR codes.
5. After deployment, run the manual checklist below against the public URLs. Do not run the demo seed command against production.

### PostgreSQL backup and restore

Use the provider's managed backup/PITR facility where available and regularly test a restore into a separate non-production database. A manual custom-format backup prompts for the password rather than embedding it in a command:

```sh
pg_dump --format=custom --no-owner --file=mealvote-backup.dump "host=<db-host> port=<db-port> dbname=<db-name> user=<db-user> sslmode=require"
pg_restore --no-owner --dbname="host=<restore-host> port=<restore-port> dbname=<empty-restore-db> user=<db-user> sslmode=require" mealvote-backup.dump
```

Never restore over production as a routine test. Store backups encrypted and separately from the application host.

## Final manual testing checklist

- Register a customer, log in, browse active canteens, and verify inactive canteens are not public.
- As a customer, view a published menu, vote, change the vote before its deadline, and confirm results are unavailable until voting closes.
- After a past meal, submit feedback; verify that customer endpoints reveal only the current customer's vote and feedback.
- As an owner, create a canteen, create and publish a four-option menu, assign/remove a chef, view results, QR, ratings, and analytics. Confirm another owner's canteen cannot be changed or queried.
- As a chef, verify assigned canteen results, feedback, and analytics; verify another canteen is denied.
- Scan the QR code from a phone on a network that can reach the deployed frontend. Confirm it opens the canonical HTTPS canteen page and the customer can continue to vote after signing in.
- Check empty, loading, validation, and network error states at desktop and mobile widths.
- Verify logout, browser tab closure, access-token expiry/refresh, and a rejected refresh token.
- Check `/api/v1/health/`, `/api/docs/`, and the production logs for startup, database, and static-file errors.

## Known limitations

- The app records votes and feedback, not actual attendance, sales, meals served, inventory, or measured food waste. Demand estimates are historical voting signals, never guaranteed servings or food quantities.
- JWTs are stored in `sessionStorage`, which reduces persistence after a browser session but is still readable by same-origin JavaScript; a future HttpOnly-cookie design and a strong Content Security Policy would further reduce token exposure if XSS occurs.
- Authentication throttling uses Django REST Framework's configured cache. The default local-memory cache is per process; multi-worker deployments should configure a shared cache or enforce equivalent limits at the gateway.
- The app has no built-in dish catalogue/chef directory API, email verification, password reset, audit log, or frontend automated tests.
- Backups, TLS, secret storage, PostgreSQL availability, and shared cache are deployment-provider responsibilities.
