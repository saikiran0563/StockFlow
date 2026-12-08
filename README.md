# StockFlow — B2B inventory & order management

[![StockFlow checks](https://github.com/saikiran0563/StockFlow/actions/workflows/ci.yml/badge.svg)](https://github.com/saikiran0563/StockFlow/actions/workflows/ci.yml)

A portfolio-grade, single-company distribution operations application. Track physical and reserved inventory, create orders, enforce role permissions and retain a ledger of every stock movement. All demo data is fictional.

## Quick start (Windows, PowerShell, no Docker)

Install Python 3.12 or 3.13 and Node.js 22 or 24 (including npm). Open PowerShell in the extracted `StockFlow` folder. Internet access is needed once to install dependencies. No paid services required.

**Terminal 1 — backend**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.seed --demo
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

This uses SQLite (`backend/stockflow.db`) for an easy first run. Using the venv Python directly avoids PowerShell execution-policy problems. The original nine tests passed locally on Python 3.12.10 and in the authoring environment on 3.13.

**Terminal 2 — frontend** (from the StockFlow root)

```powershell
cd frontend
npm ci
npm run build
npm run dev
```

If PowerShell blocks npm.ps1, use `npm.cmd install` and `npm.cmd run dev`.

Open http://127.0.0.1:5173. Swagger API docs: http://127.0.0.1:8000/docs. Health: http://127.0.0.1:8000/health. Keep both terminals running. Ctrl+C stops each service.

## PostgreSQL mode (recommended for final portfolio)

Install Docker Desktop/Compose. From the root folder:

```powershell
docker compose up --build
```

Open http://localhost:8080 (frontend), http://localhost:8000/docs (API). Compose builds the frontend and backend, initializes PostgreSQL, applies Alembic migrations and seeds demo data. `docker compose down` stops it without deleting the named database volume. Do not use `down -v` unless you intentionally want to erase all Docker database data. Local ports bind to loopback. On first build, internet access is required for container images and dependencies. The Docker and PostgreSQL runtime were not available in the authoring environment; verify this mode locally.

For a manually installed PostgreSQL server, create an empty database and set `$env:DATABASE_URL = 'postgresql+psycopg://USER:PASSWORD@localhost:5432/stockflow'` before running migrations and the API. URL-encode credentials if needed. Do not paste real credentials into Git.

## Demo accounts (local only)

Username: `admin`, `manager`, `sales`, `warehouse`, or `viewer`.
All demo accounts use `StockFlowDemo123!`. The seed command is explicit in native setup and defaults to enabled in local Docker mode. These are intentionally public sample credentials, not production secrets.

| Role | Permissions |
|---|---|
| Admin | All operations, create staff accounts |
| Manager | Catalogue, partners, orders, receipts, adjustments, audit |
| Sales | Create customers and orders; confirm/cancel orders |
| Warehouse | Receive stock and ship confirmed orders |
| Viewer | Read catalogue, inventory, order and ledger reports |

All five roles can read operational data and export inventory CSV; only admin can list/create users, only admin/manager can read audit records and manage catalogue/warehouses/suppliers or adjust stock, admin/manager/sales can create customers/orders and confirm/cancel orders, and admin/manager/warehouse can receive/ship stock. All roles can see company-wide operational data. There is no multi-tenant isolation. The backend enforces permissions; frontend controls are not the security boundary.

## Demo walkthrough

1. Sign in as sales and create an order for Apex Retail at Hyderabad Central, with 7 USB-C docks. Check its DRAFT status.
2. Confirm the order. Inventory changes from 70 physical / 0 reserved / 70 available to 70 / 7 / 63 (fresh seed).
3. Create a second order for more than 63 docks in the same warehouse and attempt confirmation. The server rejects it with HTTP 409; the order remains DRAFT.
4. Sign in as warehouse and ship the first order. Physical stock becomes 63, reserved becomes 0, available remains 63.
5. Create another order, confirm then cancel it; reserved stock is released. Check the Stock ledger and manager Audit trail.
6. Use the inventory CSV export. Try accessing a prohibited endpoint using a viewer account in Swagger.

## Stack and architecture

React + TypeScript + Vite + Tailwind CSS and custom CSS; FastAPI + Pydantic; SQLAlchemy 2 ORM; Alembic; SQLite for development and PostgreSQL for Docker; JWT bearer authentication with Argon2 password hashing; pytest + HTTPX; Docker Compose; GitHub Actions CI.

```mermaid
flowchart TD
    A[React UI] -->|REST JSON + bearer token| B[FastAPI routes]
    B --> C[Authentication and role checks]
    C --> D[Business services]
    D --> E[SQLAlchemy transaction]
    E --> F[(PostgreSQL or local SQLite)]
```

```mermaid
erDiagram
    USER ||--o{ ORDER : creates
    CUSTOMER ||--o{ ORDER : places
    WAREHOUSE ||--o{ ORDER : fulfils
    ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : priced_as
    PRODUCT ||--o{ BALANCE : tracks
    WAREHOUSE ||--o{ BALANCE : stores
    PRODUCT ||--o{ MOVEMENT : records
    WAREHOUSE ||--o{ MOVEMENT : records
    ORDER o|--o{ MOVEMENT : references
    SUPPLIER o|--o{ MOVEMENT : supplies
    USER ||--o{ MOVEMENT : performs
    USER ||--o{ AUDIT : performs
```

`backend/app/models.py`: schema and integrity constraints. `schemas.py`: request validation. `security.py`: token and password handling. `services.py`: atomic stock changes and order state machine. `main.py`: REST routes, reports and middleware. `alembic/versions`: initial schema migration. `frontend/src`: React UI, typed API client, types, styling.

### Inventory rules

`available = on_hand - reserved`. Confirmation reserves units, shipment decrements both physical and reserved units, cancellation releases reserved units, receipts increase physical stock and adjustments change physical stock only. A conditional SQL UPDATE enforces available-stock constraints atomically; the order-state update is also conditional. All line changes and ledger entries are committed together. Sort product IDs consistently for multi-line operations. Database CHECK constraints prevent negative or over-reserved stock. SQLite can reject concurrent writes as busy (503); refresh before retrying. PostgreSQL concurrency is covered by the opt-in CI test; check the actual run before claiming verification. Prices use integer paise, preserving order-time unit prices. The ledger has no mutation endpoints. It is append-only at the application level, not tamper-proof against a database administrator.

Order transitions: DRAFT → CONFIRMED → SHIPPED; DRAFT or CONFIRMED → CANCELLED. No arbitrary transition, no overselling, no deletion of historical data. Products can be edited; partners and warehouses can be created/listed. Stock reports include existing product/warehouse balances (not all hypothetical product/warehouse combinations).

### API

All endpoints except `/health` and `/api/auth/login` require a bearer token. Swagger `/docs` documents the routes and request schemas. Use OAuth2 Authorize with demo username/password. Core resources: `/api/products`, `/api/warehouses`, `/api/customers`, `/api/suppliers`, `/api/users`, `/api/orders`, `/api/inventory`, `/api/movements`, `/api/audit`, `/api/dashboard`; actions `/api/orders/{id}/confirm`, `/ship`, `/cancel`; `/api/inventory/receipts`, `/api/inventory/adjustments`; `/api/reports/inventory.csv`. List endpoints accept `limit` (1–100) and `offset`; some support search/status/warehouse filtering. The portfolio UI loads the first 100 catalog choices into dropdowns; scalable server-side option search is a future improvement.

## Tests

From `backend`:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The test suite creates an isolated temporary SQLite database. It covers auth, authorization, validation, unique SKU, reservation, shipment, cancellation, atomic multi-line rollback, insufficient inventory, receipts/adjustments, audit/reporting and ledger reconciliation. Nine tests passed in the authoring environment using Python 3.13. The migration and seed also ran successfully on a fresh local SQLite database. The initial GitHub Actions run passed backend tests and the frontend build. The expanded workflow adds an isolated PostgreSQL test job, a concurrent reservation test (skipped under SQLite), and a Docker Compose browser smoke test. See the Actions badge for the current results; do not treat configured jobs as passed until the run is green. The smoke test checks browser login, order creation, confirmation, shipment and viewer restrictions; screenshots are uploaded as CI artifacts.

## Production boundary / future enhancements

This is a local portfolio v1, not a production-certified ERP. Production mode now rejects unsafe configuration and demo passwords, disables demo seeding and API docs, and applies a bounded login throttle. The Account page supports password changes; administrators can disable or re-enable non-admin staff. Both operations revoke affected sessions. Before public exposure, configure HTTPS, initialize a fresh non-demo database and administrator, configure trusted proxy handling and edge rate limiting, review dependency audit findings, and arrange backups and monitoring. Do not reuse seeded demo databases for production. JWTs are held in browser memory, expire after one hour, and are lost on page reload. Each login creates a database-backed session; successful sign-out deletes that session and rejects subsequent reuse of its token. Migration 0002 is required. Existing pre-upgrade tokens are invalidated. There is no payment, GST invoicing, purchase-order lifecycle, stock transfer, return processing, multi-tenant SaaS or public cloud deployment. CI is configured, not CD. Supplier receipts, low-stock dashboard, CSV and audit history are included. No paid cloud or AI API is required.

## References

- FastAPI JWT/password hashing: https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/
- SQLAlchemy ORM DML: https://docs.sqlalchemy.org/en/20/orm/queryguide/dml.html
- PostgreSQL concurrency: https://www.postgresql.org/docs/current/mvcc.html
- React + TypeScript: https://react.dev/learn/typescript
- Vite: https://vite.dev/guide/
- Docker Compose startup: https://docs.docker.com/compose/how-tos/startup-order/
- OWASP API risks: https://owasp.org/www-project-api-security/

## Resume wording

After you run, understand, modify and test the project, describe your actual contribution accurately. For example: “Implemented and tested inventory reservation and order-state workflows in a Python/FastAPI and React portfolio application; used SQLAlchemy transactions and role-based authorization to preserve stock consistency.” Only claim PostgreSQL, Docker, CI and deployment after verifying them yourself. Do not invent performance metrics or commercial users.

## Portfolio validation

- [Actions runs](https://github.com/saikiran0563/StockFlow/actions): backend, frontend, PostgreSQL, and Docker/browser checks.
- For Windows local Docker validation, stop native servers if port 8000 is occupied, then run `docker compose up --build -d --wait` and open http://localhost:8080. Use `docker compose logs` to diagnose issues and `docker compose down` to stop without deleting stock.
- To run the browser smoke test on a fresh **disposable demo** Compose database, install Playwright into a separate Python environment (`python -m pip install playwright`, `python -m playwright install chromium`), then execute `python scripts/browser_smoke.py` from the repository root. It creates and ships an order, so do not run it on real business data.
- For PostgreSQL tests outside CI, create a new empty database named `stockflow_test*`, set `STOCKFLOW_TEST_DATABASE_URL` to its connection URL, then run pytest from backend. Never point tests at your normal database. The test DB is not automatically dropped.
- Deployment is deliberately not configured for a public demo with shared write-capable credentials. A secured HTTPS hosting environment and a non-demo administrator are prerequisites for production.

## Production configuration (not a live deployment)

- Use a fresh PostgreSQL database, never a shared demo database.
- Set `STOCKFLOW_MODE=production`, `DEMO_SEED=false`, a private `DATABASE_URL`, and a randomly generated persistent `JWT_SECRET` (e.g. generate locally with `python -c "import secrets; print(secrets.token_urlsafe(48))"`). Store secrets in the host's environment, not Git.
- Set `CORS_ORIGINS` to explicit HTTPS frontend origins only when cross-origin requests are needed; leave it empty for same-origin hosting.
- Apply `python -m alembic upgrade head` and create the initial administrator securely using `python -m app.seed --admin`. No migration beyond 0002 is required for this release.
- Serve the built frontend and API under the same HTTPS origin, with `/api/` proxied to the backend. Local Compose ports are loopback-only and the supplied Nginx configuration is not a TLS deployment.
- Use one backend worker for the built-in in-memory throttle, or replace it with shared/edge rate limiting. Configure trusted proxy forwarding; never trust arbitrary client-supplied IP headers. The built-in limit is 10 login attempts per client and 120 total per minute per process.
- Users can change their own password from Account (all their sessions are revoked). Administrators can disable/re-enable non-admin staff from Users; administrator accounts are deliberately protected from that UI operation. Account recovery remains an administrative procedure, not self-service.
- The frontend production build hides local demo hints. The production API refuses the known demo password even if a demo account is accidentally present. Do not deploy any demo database.
- CI includes dependency audit reports; review and remediate findings before exposing the service. A successful build does not establish production security certification.

### Windows startup (local PostgreSQL)

From the root, run ` .\start-backend.ps1` in one PowerShell terminal and ` .\start-frontend.ps1` in another, after completing dependency setup. The backend helper prompts for your local database password and applies outstanding migrations. Open http://127.0.0.1:5173.
