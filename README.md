# PowerWise AI

PowerWise AI is a household electricity analytics platform that turns meter readings into consumption trends and practical insights. Each self-service account receives a private household for manual readings, CSV import, period comparisons, anomaly detection, configurable bill estimates, recommendations, reports, and appliance savings simulation. The local database is also seeded with clearly labelled synthetic demo data, but new accounts start with an empty household.

## Problem and solution

Households often receive a high electricity bill without enough information to understand when or how their electricity use changed. PowerWise AI organizes meter readings into understandable daily trends and period comparisons, with explicit data-source labels and a simple way to add or import readings.

## Features

- Overview of measured or demo electricity consumption.
- Daily consumption chart with 7-, 30-, and 90-day ranges.
- Comparison against the preceding period.
- Manual meter-reading entry.
- CSV validation, preview, duplicate detection, and import.
- FastAPI backend with interactive API documentation.
- SQLAlchemy persistence, using local SQLite by default and supporting PostgreSQL through configuration.
- Anomaly detection with Isolation Forest when enough daily readings are available and a statistical fallback otherwise.
- Monthly consumption and bill forecasting from measured daily readings, using linear regression with a historical-average fallback.
- Household-configurable per-kWh tariffs, fixed monthly charges, and additional monthly charges. No universal tariff is assumed.
- Appliance-based before-and-after energy and cost simulation using user-entered power ratings and usage assumptions.
- Explainable usage recommendations computed locally from meter readings, period comparisons, and detected anomalies; no external AI service is used.
- Downloadable CSV energy reports with a period summary and daily measured readings. Missing days have blank usage values rather than being presented as zero consumption.
- Self-service email/password accounts with mandatory email verification, single-use password recovery, private household data, and secure server-managed sessions.

Demo readings are synthetic and are not measurements from a real household. Anomaly flags indicate unusual data patterns, not proof of an electrical fault or energy waste. Forecasts and simulator results are estimates, not guaranteed bills or savings. Recommendations are evidence-based prompts, not guaranteed savings advice.

## Architecture

- `frontend/`: Next.js App Router, React, TypeScript, Tailwind CSS, and Recharts.
- `backend/`: FastAPI routes, Pydantic schemas, SQLAlchemy models, and analytics/data services.
- `DATABASE_URL`: SQLAlchemy connection string. SQLite is the local default; PostgreSQL can be configured when available.

The backend creates the initial schema (including the tariff settings table) and seeds the demo household on startup if no readings exist. No external AI API or database service is required for the local demo.
New accounts receive an empty household. Existing seeded demo data is not available through a shared demo login.

## Prerequisites

- Node.js 22.12 or newer and npm.
- Python 3.12 or newer.

## Setup

From the repository root, copy `.env.example` to `.env` and adjust values if needed. The backend reads this root `.env` when started from `backend/`; the frontend defaults to `http://localhost:8000/api`.

### Backend (PowerShell)

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API is available at `http://localhost:8000`; OpenAPI documentation is at `http://localhost:8000/docs`.

### Run with Docker Compose

From the repository root, start both services with a persistent SQLite data volume:

```powershell
docker compose up --build
```

Open `http://localhost:3000` for the public landing page. Use **Get started** to create an account or **Sign in** to open the household dashboard at `/app`. The API is available at `http://localhost:8000`. Stop the services with `Ctrl+C` and `docker compose down`. The named `powerwise-data` volume is retained when services stop. Set `NEXT_PUBLIC_API_URL` before building if browsers should reach the API at a different address; this value is embedded into the frontend at build time.

Compose also starts Mailpit for local email verification. Registration and password-reset messages are captured locally at `http://localhost:8025`; they are not sent to real email addresses. Configure the SMTP variables below to use a real provider instead.

### Deploy to Azure Container Apps

The `infra/` deployment provisions Azure Container Apps for the frontend and API, Azure Database for PostgreSQL Flexible Server on a private delegated subnet, Azure Container Registry, private DNS, and Log Analytics. The database has no public endpoint. A temporary Container Apps job creates a restricted `powerwise_app` database role; the API does not receive the PostgreSQL server administrator password. The job is deleted after successful provisioning.

Requirements:

- An Azure subscription and permission to create the listed resources and assign `AcrPull` to the app's managed identity and `AcrPush` to the deployment principal (for example, `Owner`, or `Contributor` plus `User Access Administrator` at the deployment scope).
- Azure CLI, Docker is not required locally because images are built remotely in ACR.
- Register the `Microsoft.App`, `Microsoft.Authorization`, `Microsoft.ContainerRegistry`, `Microsoft.DBforPostgreSQL`, `Microsoft.ManagedIdentity`, `Microsoft.Network`, and `Microsoft.OperationalInsights` resource providers if they are not already registered.

Sign in, select the subscription, and install/update the Container Apps CLI extension:

```powershell
az login
az account set --subscription "<subscription-id-or-name>"
az extension add --name containerapp --upgrade
```

Configure SMTP in the current PowerShell session if email verification and password recovery should work after deployment. The password is prompted securely by the script when SMTP host and username are supplied; do not put it in source control or a command-line argument.

```powershell
$env:SMTP_HOST = "smtp.example"
$env:SMTP_PORT = "587"
$env:SMTP_USERNAME = "your-smtp-user"
$env:SMTP_FROM_EMAIL = "powerwise@example"
$env:SMTP_STARTTLS = "true"
$env:SMTP_USE_SSL = "false"
```

Deploy from the repository root:

```powershell
.\infra\deploy.ps1 -ResourceGroup "powerwise-rg" -Location "eastus"
```

The script compiles each Bicep template, provisions infrastructure, grants the deployment principal `AcrPush` on the new registry, builds and pushes timestamped images in ACR, runs the private database-role bootstrap job, removes that job, and deploys both apps. It prompts for the PostgreSQL administrator and application database passwords; reuse the same application database password when redeploying. If Azure CLI cannot resolve the signed-in principal, pass its object ID with `-DeploymentPrincipalObjectId`. Temporary ARM parameter files containing these values are written to the operating system's temporary directory and removed by the script. Use a protected local account and do not interrupt the script during secret cleanup. SMTP is optional, but email-dependent account registration and recovery need valid SMTP settings.

The frontend URL and API URL are printed when deployment succeeds. PostgreSQL starts empty; the local SQLite database and its demo data are not migrated. The default sizing uses a small `Standard_B1ms` burstable database, Basic ACR, 30-day log retention, and one minimum replica per app. Use `-PostgresSkuName` and `-PostgresSkuTier` to choose a size available in your region; the default region must support both Container Apps and PostgreSQL Flexible Server. Azure charges vary by region and usage; check your subscription's pricing before deploying. Delete the resource group when finished to remove the deployed resources.

### API routes

- `POST /api/auth/register`, `POST /api/auth/verify-email`, and `POST /api/auth/resend-verification`: register a household and verify its email before sign-in.
- `POST /api/auth/login`, `POST /api/auth/logout`, and `GET /api/auth/me`: create or revoke a session and retrieve the signed-in account.
- `POST /api/auth/password-reset/request` and `POST /api/auth/password-reset/confirm`: request a reset email and set a new password with its one-time link.
- All household data and analytics endpoints require a signed-in session and enforce household ownership. Session cookies are HttpOnly, SameSite=Lax, and valid for 14 days.
- `GET /api/anomalies?days=90` and `POST /api/anomalies/detect?days=90`: analyze recent daily readings. Isolation Forest is used with at least 14 observed days; shorter histories or an unavailable ML dependency use the statistical detector.
- `GET /api/tariff?household_id=1`: check whether a household tariff is configured.
- `PUT /api/tariff?household_id=1`: save `rate_per_kwh`, `fixed_charge`, and `additional_charges`.
- `POST /api/forecast`: forecast the current calendar month's consumption and bill from the stored tariff and observed daily readings.
- `POST /api/simulator/calculate`: calculate appliance-based current and scenario use and estimated cost from the stored per-kWh rate.
- `GET /api/recommendations?days=30`: return explainable local-rule suggestions based on household usage and anomalies.
- `GET /api/reports/energy.csv?days=30`: download a CSV period summary and daily readings.

Configure a tariff in the **Bill forecast** screen before requesting bill or simulator cost estimates. Enter all charges in the same currency used by your utility. The calculator currently supports one per-kWh rate and monthly charges; it does not apply tiered rates, taxes, or utility-specific billing-period rules.

The forecast uses a linear regression over up to 90 days of observed daily totals when at least 14 distinct days are available. With fewer observations or without the ML package, it uses the historical-average fallback. Missing days are excluded from model training; they are not treated as zero-use measurements. The estimate projects the current calendar month and may differ from a utility bill.

The appliance calculator uses:

```text
monthly kWh = power rating (W) × quantity × hours/day × days/month ÷ 1000
estimated usage cost = monthly kWh × configured rate per kWh
```

Appliance ratings and usage are simulation inputs provided by the user; simulated savings are not measured results.

For PostgreSQL, set `DATABASE_URL` in the root `.env`, for example:

```text
DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/powerwise
```

### Frontend

In another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` for the landing page. Sign in at `/app`, or create an account at `/register`. If the API uses a different address, set `NEXT_PUBLIC_API_URL` in `frontend/.env.local` to the API base URL (for example `http://localhost:8000/api`).

## First-time user walkthrough

1. Open the landing page, choose **Get started**, create an account, verify your email, and sign in.
2. On the empty Overview, choose **Add or import readings**. Export daily or interval usage from your utility or meter app, or enter a reading manually under **Readings & imports**.
3. For a CSV, use the **Download 7-day example CSV** button as a format guide, then replace its sample values with your own readings. Select the file, choose **Preview file**, review any invalid or duplicate rows, and choose **Confirm import**.
4. Set your electricity rate in **Bill forecast**, then explore your consumption trends, recommendations, and unusual usage.

PowerWise does not connect to a smart meter automatically. The dashboard analyzes readings you add or import; its refresh time indicates when app data was refreshed, not a live meter feed. An empty Overview for a new account is expected, not a failure.

## CSV format

Upload a UTF-8 `.csv` file with these required columns; the signed-in user's household is selected automatically:

```csv
timestamp,consumption_kwh
2026-01-01T12:00:00Z,8.75
```

An optional `household_id` column is accepted only when it matches the signed-in user's household. Timestamps should be ISO 8601. Naive timestamps are treated as UTC. Values must be non-negative and no more than 100,000 kWh per reading. Imports are limited to 5 MB and 10,000 rows. The upload preview identifies invalid rows and duplicates before import.

Passwords must contain at least 12 characters and are hashed with Argon2id. Email verification links expire after 24 hours; password reset links expire after one hour. Tokens are random, single-use, and stored only as SHA-256 hashes. A successful password reset revokes all active sessions for that account.

For Docker Compose, the local Mailpit inbox is configured by default. To deliver messages through a real email provider, set the SMTP values in the root `.env` before accepting registrations:

```text
FRONTEND_BASE_URL=https://your-powerwise.example
SMTP_HOST=smtp.example
SMTP_PORT=587
SMTP_USERNAME=your-smtp-user
SMTP_PASSWORD=your-smtp-password
SMTP_FROM_EMAIL=powerwise@example
SMTP_STARTTLS=true
SMTP_USE_SSL=false
```

For implicit TLS (commonly port 465), set `SMTP_USE_SSL=true` and `SMTP_STARTTLS=false`. Registration and verification resend are unavailable until an SMTP host and sender address are configured. Password reset requests return the same response for known and unknown addresses. Keep SMTP credentials in environment configuration, not source control. The `FRONTEND_BASE_URL` must be the public browser-reachable application URL used in email links.

Authentication requests are throttled using persisted database counters: registration, verification resend, and reset requests are limited to 5 per hour per IP and email where applicable; login is limited to 10 attempts per 15 minutes per IP and email. Registration, verification resend, and password reset use generic responses so they do not disclose whether an email address is registered. Configure trusted reverse-proxy networking carefully because client IP throttling uses the connection peer address and does not trust forwarded headers. Browser sessions use HttpOnly, SameSite=Lax cookies. Set `AUTH_COOKIE_SECURE=true` when serving the application over HTTPS; keep it false only for local HTTP development.

## Tests

Backend:

```powershell
cd backend
python -m pytest
```

Frontend:

```powershell
cd frontend
npm test
npm run lint
npm run typecheck
npm run build
```

## Screenshots

Screenshots will be added after the interface is available.

## Future improvements

- Automated backup and restore runbooks for deployed PostgreSQL data.
