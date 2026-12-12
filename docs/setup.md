# Local setup, testing and deployment notes

[Back to README](../README.md)

## Native PostgreSQL

Follow the dependency installation steps in the root README. Use PostgreSQL 17 for parity with CI, or a compatible installed version. In psql as a database administrator, create a dedicated local role and database if they do not exist:

```sql
CREATE ROLE stockflow_user WITH LOGIN;
\password stockflow_user
CREATE DATABASE stockflow OWNER stockflow_user;
```

The psql password command prompts rather than embedding the password in SQL history.

The Windows startup helper assumes localhost:5432, database stockflow and role stockflow_user. To initialize a fresh PostgreSQL database in PowerShell, run this from the repository root after installing the backend dependencies:

```powershell
cd backend
$credential = Get-Credential -UserName "stockflow_user" -Message "Local PostgreSQL password"
$password = [uri]::EscapeDataString($credential.GetNetworkCredential().Password)
$env:DATABASE_URL = "postgresql+psycopg://stockflow_user:$($password)@localhost:5432/stockflow"
Remove-Variable password, credential
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.seed --demo
Remove-Item Env:DATABASE_URL
cd ..
```

After this initial local seed, use the two startup scripts in separate terminals. The seed skips databases that already contain users. It creates fictional stock and sample accounts, not a migration of existing SQLite data.

If PowerShell restricts script execution, use the README's direct venv Python and npm.cmd commands; set the PostgreSQL URL in that backend terminal for native PostgreSQL. Do not weaken system-wide execution policy.

## Docker and browser smoke tests

Docker Compose binds the local API and UI to loopback. Stop native servers if port 8000 is in use. Run `docker compose up --build -d --wait`, then check http://localhost:8080 and http://localhost:8000/health. Use `docker compose logs` to diagnose problems. `docker compose down` preserves the named database volume. Only use `docker compose down -v` if intentionally deleting disposable Docker data.

The browser smoke test creates and ships demo orders. Run it only against a fresh disposable demo environment:

```bash
python -m pip install playwright
python -m playwright install chromium
python scripts/browser_smoke.py
```

Screenshots are created under the ignored artifacts directory. CI uploads them as a workflow artifact.

## PostgreSQL integration tests

Create a dedicated, empty PostgreSQL database whose name begins with stockflow_test. Set STOCKFLOW_TEST_DATABASE_URL to its connection URL before running pytest from backend. Tests guard against non-test database names and non-empty databases. They do not automatically drop the database. Never use a normal application database for tests.

## Production checklist (not deployed)

- Fresh non-demo PostgreSQL database.
- STOCKFLOW_MODE=production, DEMO_SEED=false, a private DATABASE_URL and a securely generated persistent JWT_SECRET.
- Explicit HTTPS CORS origins when needed; empty for same-origin hosting.
- Apply Alembic migrations through 0002 and create an initial administrator with `python -m app.seed --admin`.
- Serve frontend and API behind HTTPS under the same origin; the supplied local Nginx config is not a TLS deployment.
- Use one backend worker for the built-in in-memory limiter or configure a shared/edge limiter; configure trusted proxy forwarding. Limits are 10 login attempts per client and 120 total per minute per process.
- Review dependency audit findings, backups, monitoring and account recovery procedures before public exposure.

Generate a secret locally using `python -c "import secrets; print(secrets.token_urlsafe(48))"`; do not commit it or any database URL containing credentials. Production frontend builds hide local demo hints; production backend rejects the public demo password. There is no deployed cloud service or continuous deployment workflow.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Frontend cannot access API | Verify backend health and Vite proxy; check port 8000 |
| PostgreSQL authentication fails | Check service, role, password and database ownership |
| Missing auth_sessions table | Run Alembic upgrade head against the intended database |
| Unexpected SQLite database | Check DATABASE_URL in the backend process or use startup helper |
| Login rejected after restart | Log in again; development may generate an ephemeral signing secret |
| npm.ps1 blocked | Use npm.cmd |
