# PowerWise AI

PowerWise AI is a household electricity analytics platform that turns meter readings into clear consumption trends and practical insights. Day 1 provides a working dashboard, 90 days of clearly labelled synthetic demo readings, manual readings, CSV import, and period comparisons.

## Problem and solution

Households often receive a high electricity bill without enough information to understand when or how their electricity use changed. PowerWise AI organizes meter readings into understandable daily trends and period comparisons, with explicit data-source labels and a simple way to add or import readings.

## Day 1 features

- Overview of measured or demo electricity consumption.
- Daily consumption chart with 7-, 30-, and 90-day ranges.
- Comparison against the preceding period.
- Manual meter-reading entry.
- CSV validation, preview, duplicate detection, and import.
- FastAPI backend with interactive API documentation.
- SQLAlchemy persistence, using local SQLite by default and supporting PostgreSQL through configuration.

Demo readings are synthetic and are not measurements from a real household. The application does not currently calculate bills, detect anomalies, or provide AI-generated recommendations; those are planned for later development days.

## Architecture

- `frontend/`: Next.js App Router, React, TypeScript, Tailwind CSS, and Recharts.
- `backend/`: FastAPI routes, Pydantic schemas, SQLAlchemy models, and analytics/data services.
- `DATABASE_URL`: SQLAlchemy connection string. SQLite is the local default; PostgreSQL can be configured when available.

The backend creates the initial schema and seeds the demo household on startup if no readings exist. No external AI API or database service is required for the local demo.

## Prerequisites

- Node.js 20.9 or newer and npm.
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

```powershell
cd backend
python -m pytest
```

## Development roadmap

- Day 1: foundation, demo data, readings, CSV import, and consumption dashboard.
- Day 2: anomaly detection, configurable tariff calculations, bill forecasting, and savings simulation.
- Day 3: recommendations, reports/export, final integration, and deployment.

## Screenshots

Screenshots will be added after the interface is available.

## Future improvements

- Anomaly detection with transparent baselines.
- Configurable tariffs and bill forecasting.
- Appliance-based savings simulation.
- Consumption-grounded recommendations and reports.
- Authentication and household-level access controls.
- Deployment configuration for managed PostgreSQL and frontend hosting.
