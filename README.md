# PowerWise AI

PowerWise AI is a household electricity analytics platform that turns meter readings into consumption trends and practical insights. The Day 1 foundation and Day 2 analytics are delivered on a working dashboard with 90 days of clearly labelled synthetic demo readings, manual readings, CSV import, period comparisons, anomaly detection, configurable bill estimates, and an appliance savings simulator.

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

Demo readings are synthetic and are not measurements from a real household. Anomaly flags indicate unusual data patterns, not proof of an electrical fault or energy waste. Forecasts and simulator results are estimates, not guaranteed bills or savings. Recommendations are evidence-based prompts, not guaranteed savings advice.

## Architecture

- `frontend/`: Next.js App Router, React, TypeScript, Tailwind CSS, and Recharts.
- `backend/`: FastAPI routes, Pydantic schemas, SQLAlchemy models, and analytics/data services.
- `DATABASE_URL`: SQLAlchemy connection string. SQLite is the local default; PostgreSQL can be configured when available.

The backend creates the initial schema (including the tariff settings table) and seeds the demo household on startup if no readings exist. No external AI API or database service is required for the local demo.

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

Open `http://localhost:3000`; the API is available at `http://localhost:8000`. Stop the services with `Ctrl+C` and `docker compose down`. The named `powerwise-data` volume is retained when services stop. Set `NEXT_PUBLIC_API_URL` before building if browsers should reach the API at a different address; this value is embedded into the frontend at build time.

### Day 2 API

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

Open `http://localhost:3000`. If the API uses a different address, set `NEXT_PUBLIC_API_URL` in `frontend/.env.local` to the API base URL (for example `http://localhost:8000/api`).

## CSV format

Upload a UTF-8 `.csv` file with these required columns:

```csv
timestamp,household_id,consumption_kwh
2026-01-01T12:00:00Z,1,8.75
```

Timestamps should be ISO 8601. Naive timestamps are treated as UTC. Values must be non-negative and no more than 100,000 kWh per reading. Imports are limited to 5 MB and 10,000 rows. The upload preview identifies invalid rows and duplicates before import.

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

- Authentication and household-level access controls.
- Deployment configuration for managed PostgreSQL and frontend hosting.
