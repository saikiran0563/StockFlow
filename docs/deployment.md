# Cloud deployment readiness (free-only portfolio)

StockFlow is currently a local demonstration, not a publicly hosted ERP. The reproducible Docker Compose setup is the reference environment. Do not deploy the development stack publicly: its seed accounts are deliberately known, and the default database settings are local-only.

## Architecture requirements

- Serve the browser frontend and `/api/` through the same HTTPS origin. The front end uses relative API URLs; the existing nginx config proxies to the Docker Compose service named `backend`.
- Run the FastAPI backend on a supported Python version; run Alembic migrations before serving traffic.
- Supply a durable PostgreSQL instance with an appropriate TLS configuration and a least-privilege application account.
- Set `STOCKFLOW_MODE=production`, `DEMO_SEED=false`, a persistent high-entropy `JWT_SECRET`, and a PostgreSQL `DATABASE_URL` using the psycopg driver. Use explicit HTTPS CORS origins only if separate origins are necessary.
- Bootstrap a unique admin with `python -m app.seed --admin` from the migrated backend environment. Keep credentials outside Git; never enable the local demo password on a public instance.
- Check API health, permissions, migrations, authentication, concurrent inventory reservations, backup/restore, browser walkthrough and logs before publishing.

## Free-only hosting gates

Do not provision paid compute, disks, databases or domains. Confirm the chosen plan and quotas on official hosting documentation and in the billing dashboard immediately before creating resources. Avoid a short-lived database for a long-lived portfolio link; document sleep/cold-start behavior and quota exhaustion. A free service can still be unsuitable even if it has no monthly fee.

On Render, separate Docker Compose service hostnames are not automatically available to unrelated public services. A cloud deployment needs a supported same-origin gateway/backend topology or deliberate changes to frontend API routing, plus reliable database credentials. Render's free PostgreSQL offering is time limited; using it would require a temporary demo with an explicit expiry, not a permanent portfolio link. See [official free-service documentation](https://render.com/docs/free).

## Local release rehearsal

Use a disposable Compose project and fictional test data. Never reuse or delete a real database. Ensure the example ports (8000/8080) are available.

1. Start with `compose.yaml` and a private environment file copied from `.env.example`. Choose a separate test database password and JWT secret; production flags must be set explicitly for a production-mode rehearsal.
2. Run `docker compose --env-file .env.release -p stockflow-release up --build -d --wait` after preparing that file. Ensure the environment has production mode and demo seeding disabled.
3. Create the first administrator interactively via `docker compose --env-file .env.release -p stockflow-release exec backend python -m app.seed --admin`.
4. Open the local frontend at `http://127.0.0.1:8080` and check login, inventory, order confirmation/cancellation, permissions, data persistence and export. This local rehearsal is not a public HTTPS deployment.
5. Stop the disposable stack with `docker compose --env-file .env.release -p stockflow-release down`. Preserve volumes unless they are explicitly disposable and you intend to delete them.

## Status checklist

- [x] Local Compose setup, migrations and production guardrails in source
- [x] Documented CI and browser verification
- [ ] Production-mode rehearsal and unique admin bootstrap verified
- [ ] Sustainable no-cost hosting and durable database confirmed
- [ ] HTTPS and same-origin API routing verified on selected provider
- [ ] Security, backup/restore and post-deployment verification completed

No cloud resources are created by this guide. Publish a live demo link only after the actual deployment and these checks succeed.
