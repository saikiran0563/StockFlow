# Changelog

Notable changes to StockFlow. These are documented project milestones, not published GitHub releases.

## v1.1 — Local security and verification milestone

- Production configuration validation, public demo credential restrictions and login throttling.
- Account password changes; non-admin staff deactivation/reactivation and session revocation.
- Security headers and dependency audit jobs.
- Database-backed logout and migration 0002 for authentication sessions.
- Expanded role-permission tests, PostgreSQL concurrency tests, Docker/browser CI and Windows startup helpers.

Implementation merged through [PR #1](https://github.com/saikiran0563/StockFlow/pull/1) and [PR #2](https://github.com/saikiran0563/StockFlow/pull/2). The [v1.1 main-branch checks](https://github.com/saikiran0563/StockFlow/actions/runs/48007554056) passed.

## v1.0 — Initial local portfolio application

- Product, warehouse, customer and supplier catalogues.
- Stock receipts, adjustments, reservation and order-state workflow.
- Dashboard, ledger, audit trail and inventory CSV export.
- Five user roles, FastAPI API, React UI and SQLAlchemy/Alembic persistence.

## Documentation update

- Recruiter-focused README, linked setup and API documentation, architecture diagrams, demo instructions and security notes.
- Application source and database migrations unchanged.
