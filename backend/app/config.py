"""Explicit local/production settings; fail closed for unsafe deployments."""
import os
from urllib.parse import urlsplit
from sqlalchemy.engine import make_url

MODE = os.getenv("STOCKFLOW_MODE", "development").strip().lower()
if MODE not in {"development", "production"}:
    raise RuntimeError("STOCKFLOW_MODE must be development or production")
PRODUCTION = MODE == "production"
DEMO_PASSWORD = "StockFlowDemo123!"
JWT_SECRET = os.getenv("JWT_SECRET", "")
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "" if PRODUCTION else "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()]
if PRODUCTION:
    if len(JWT_SECRET) < 32 or len(set(JWT_SECRET)) < 10 or JWT_SECRET.startswith("test-only"):
        raise RuntimeError("Production requires a strong persistent JWT_SECRET")
    url = make_url(os.environ.get("DATABASE_URL", "sqlite:///local.db"))
    if url.get_backend_name() != "postgresql":
        raise RuntimeError("Production requires PostgreSQL")
    if os.getenv("DEMO_SEED", "false").lower() not in {"false", "0"}:
        raise RuntimeError("Demo seeding must be disabled in production")
    for origin in CORS_ORIGINS:
        parts = urlsplit(origin)
        if parts.scheme != "https" or not parts.hostname or parts.path or parts.query or parts.fragment or parts.username or "*" in origin:
            raise RuntimeError("Production CORS origins must be explicit HTTPS origins")
