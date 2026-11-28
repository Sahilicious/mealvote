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
- Node.js 20 or newer and npm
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
   npm install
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

The backend currently has no dish catalogue or chef directory API. Menu forms therefore accept existing dish IDs, and chef assignment accepts a chef's user ID; those records must already exist. Backend permissions and validation remain authoritative.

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

`.env.example` lists the supported local settings. Copy it to `.env`; `.env` is ignored by Git. Django configuration uses environment variables and does not require secrets to be committed. In production, set `DJANGO_DEBUG=false`, provide a strong `DJANGO_SECRET_KEY`, restrict `DJANGO_ALLOWED_HOSTS`, and use managed PostgreSQL credentials over TLS.
