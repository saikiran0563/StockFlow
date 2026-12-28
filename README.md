# StockFlow

**Inventory and order management for B2B distribution operations.**

[![CI checks](https://github.com/saikiran0563/StockFlow/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/saikiran0563/StockFlow/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12%20%7C%203.13-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![React](https://img.shields.io/badge/React-TypeScript-149ECA)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-4169E1)
![Status](https://img.shields.io/badge/Status-Local%20portfolio-64748b)

StockFlow is a single-company full-stack portfolio application that helps a distribution business track stock across warehouses, manage sales orders and enforce staff permissions. Its core engineering challenge is preventing overselling when orders compete for the same inventory.

**Current status:** v1.1 local portfolio edition. Cloud deployment is not configured. All seeded data is fictional. See [free-only deployment readiness](docs/deployment.md) for the prerequisites and release rehearsal.

## Highlights

| Feature | What it demonstrates |
| --- | --- |
| Inventory reservation | Atomic stock updates and database constraints protect available quantities |
| Order workflow | Draft → confirmed → shipped; cancel draft or confirmed orders |
| Multi-warehouse stock | Product balances, receipts, adjustments and low-stock alerts |
| Role-based access | Five staff roles; server-side permission checks |
| Session security | JWT bearer tokens, Argon2 hashes, session revocation and account controls |
| Traceability | Stock movement ledger, audit history and CSV export |
| Quality checks | Backend tests, PostgreSQL concurrency coverage, frontend build and Playwright smoke tests |

## Application preview

![StockFlow dashboard — inventory metrics and order pipeline](docs/screenshots/dashboard.png)

*Local application with fictional demo data.*

| Inventory management | Sales order creation |
| --- | --- |
| [![Inventory controls and stock balances](docs/screenshots/inventory.png)](docs/screenshots/inventory.png) | [![Sales order creation](docs/screenshots/orders.png)](docs/screenshots/orders.png) |

**[View all 16 application screenshots →](docs/screenshots/README.md)** — sign-in, dashboard, products, inventory, orders, customers, suppliers, warehouses, ledger, audit and staff administration.

The [successful main-branch CI run](https://github.com/saikiran0563/StockFlow/actions/runs/49346436353) also generated browser-test screenshots using a disposable demo database; these are available as a workflow artifact until it expires.

## Architecture

```mermaid
flowchart LR
    U[Browser] --> F[React + TypeScript]
    F -->|REST JSON + bearer token| A[FastAPI]
    A --> R[Authentication + RBAC]
    R --> S[Business services]
    S --> O[SQLAlchemy transactions]
    O --> D[(PostgreSQL / SQLite)]
```

| Layer | Technology |
| --- | --- |
| Frontend | React, TypeScript, Vite, Tailwind CSS, custom CSS |
| Backend | Python, FastAPI, Pydantic |
| Data | PostgreSQL, SQLAlchemy 2, Alembic; SQLite for quick local setup |
| Security | PyJWT, Argon2, database-backed sessions |
| Testing and tooling | Pytest, HTTPX, Playwright, Docker Compose, GitHub Actions |

[Detailed architecture and ER diagram](docs/architecture.md) · [API and role reference](docs/api.md)

## Run locally

Prerequisites: Python 3.12 or 3.13, Node.js 22 or 24, npm and Git. Docker is optional.

```powershell
git clone https://github.com/saikiran0563/StockFlow.git
cd StockFlow
```

### Option A — Windows quick start (SQLite)

**Terminal 1 — backend**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.seed --demo
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — frontend** (from repository root)

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

- UI: http://127.0.0.1:5173
- Swagger: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health

These commands assume a fresh local development environment without a pre-existing `DATABASE_URL` override. Stop each server with Ctrl+C.

### Option B — Native PostgreSQL on Windows

Use a running local PostgreSQL server, a database named `stockflow` owned by a login role named `stockflow_user`, and the same installed backend and frontend dependencies. The backend startup helper prompts for the database password, verifies the connection and applies migrations.

```powershell
# Terminal 1 (repository root)
.\start-backend.ps1

# Terminal 2 (repository root)
.\start-frontend.ps1
```

The helper does not seed a fresh PostgreSQL database. See [full local setup and initial seed](docs/setup.md) before first use.

### Option C — Docker Compose

```bash
docker compose up --build -d --wait
```

Open http://localhost:8080. Compose initializes a local PostgreSQL instance, migrates it and seeds fictional demo data by default. Stop with `docker compose down` to retain data.

[Full setup, troubleshooting and production boundaries](docs/setup.md)

## Local demo accounts

All five seeded accounts use the public **local-only** sample password `StockFlowDemo123!`.

| Username | Role |
| --- | --- |
| admin | Staff administration and all business operations |
| manager | Catalogue, partners, adjustments, orders, audit |
| sales | Customers, order creation, confirmation and cancellation |
| warehouse | Receipts and confirmed-order shipment |
| viewer | Read-only operational access and inventory export |

Do not deploy a seeded demo database publicly. Production mode rejects this sample password.

## Example workflow

For a freshly seeded warehouse with 70 USB-C docks:

| Step | On hand | Reserved | Available |
| --- | ---: | ---: | ---: |
| Initial balance | 70 | 0 | 70 |
| Confirm order for 7 | 70 | 7 | 63 |
| Ship order | 63 | 0 | 63 |

The API rejects confirmation of an order exceeding available stock. Cancelling a confirmed order releases its reservation.

[Hands-on demo walkthrough](docs/demo.md)

## Testing

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Tests use an isolated SQLite database by default. PostgreSQL tests require a separate empty test database. Do not point tests at your operational database.

The [main-branch v1.1 validation run](https://github.com/saikiran0563/StockFlow/actions/runs/48007554056) completed successfully, including Python 3.12/3.13, PostgreSQL, React build, Docker/browser smoke and dependency audit jobs. Dependency audits are advisory; review findings before public hosting.

## Repository structure

```text
StockFlow/
├── backend/
│   ├── app/                 # FastAPI, models, schemas, services, security
│   ├── alembic/             # Database migrations
│   └── tests/               # Backend integration tests
├── frontend/src/            # React UI and typed API client
├── docs/                    # Architecture, setup, API and demo
├── scripts/browser_smoke.py # Browser verification
├── .github/workflows/ci.yml # Automated checks
├── compose.yaml
├── start-backend.ps1
└── start-frontend.ps1
```

## Project documentation

- [Architecture and database model](docs/architecture.md)
- [API endpoints and access control](docs/api.md)
- [Setup and deployment notes](docs/setup.md)
- [Demo and screenshots](docs/demo.md)
- [Change history](CHANGELOG.md)
- [Security policy](SECURITY.md)

## Scope and limitations

Designed for a single company, not multi-tenant SaaS. There is no payment processing, GST invoicing, purchase order lifecycle, stock transfer or returns workflow. The UI loads the first 100 catalogue choices in dropdowns. Deployment, HTTPS configuration, shared rate limiting, backups and operational monitoring are future work. This portfolio project is not a production-certified ERP.

**License:** No open-source license has been selected. Public repository visibility does not itself grant reuse rights.
