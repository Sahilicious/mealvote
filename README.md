# MealVote

MealVote is a full-stack foundation for a smart canteen meal planning and demand management system. This initial setup contains a Django REST API, PostgreSQL configuration, and a React/TypeScript landing page. Business features are not implemented yet.

## Architecture

- `backend/` is an independent Django project. `config/` holds application configuration and routes; `health/` contains the public API health check.
- `frontend/` is an independent Vite React application. Its page is composed in React and styled with Tailwind CSS. Axios and React Router are included for future API and page work.
- PostgreSQL runs as a locally installed service. Django reads credentials and allowed origins from environment variables.
- Swagger UI is served by Django at `/api/docs/` and the OpenAPI schema at `/api/schema/`.

## Prerequisites

- Python 3.11 or newer
- Node.js 20 or newer and npm
- PostgreSQL 14 or newer, installed and running locally

## Local setup

Run commands from the repository root unless noted otherwise.

1. Copy `.env.example` to `.env`, then set your local database password and a Django secret key. Ensure the database host and port match your PostgreSQL installation. This setup uses port `2003`.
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

## API endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/health/` | Public service health check |
| POST | `/api/v1/auth/token/` | Obtain a JWT pair (Django users only) |
| POST | `/api/v1/auth/token/refresh/` | Refresh a JWT access token |
| GET | `/api/schema/` | OpenAPI schema |
| GET | `/api/docs/` | Swagger UI |

## Data model

The `meals` Django app owns the domain models. A `User` can own multiple `Canteen` records and can join canteens through `CanteenMembership` (one membership per user/canteen). Each canteen has one `DailyMenu` per date. A menu has four `MenuOption` rows, each linking a `Dish`; a `Vote` belongs to one menu, one of its options, and one customer. `MealFeedback` links a customer, dish, and canteen for a meal date.

The database enforces uniqueness for email, membership, menu date, menu dish/order, one vote per customer/menu, and one feedback per customer/dish/date. Check constraints bound menu option positions to 1–4 and ratings to 1–5. PostgreSQL deferred triggers enforce exactly four options when a transaction commits; a vote trigger verifies option/menu consistency and the voting deadline. Create a menu and its four options in one transaction.

Run the model tests from `backend/` with `pytest`. The PostgreSQL user used by the test runner needs permission to create the temporary `test_mealvote` database. For local development, a PostgreSQL administrator can grant it with `ALTER ROLE mealvote CREATEDB;`; revoke it after testing with `ALTER ROLE mealvote NOCREATEDB;`. Alternatively, have the administrator create `test_mealvote` owned by `mealvote`, then run `pytest --reuse-db`.

## Configuration

`.env.example` lists the supported local settings. Copy it to `.env`; `.env` is ignored by Git. Django configuration uses environment variables and does not require secrets to be committed. In production, set `DJANGO_DEBUG=false`, provide a strong `DJANGO_SECRET_KEY`, restrict `DJANGO_ALLOWED_HOSTS`, and use managed PostgreSQL credentials over TLS.
