import os, tempfile
from pathlib import Path
from sqlalchemy.engine import make_url

# Default to a disposable SQLite file; PostgreSQL is opt-in and must be empty.
_tmp = tempfile.TemporaryDirectory()
test_url = os.environ.get("STOCKFLOW_TEST_DATABASE_URL")
if test_url:
    url = make_url(test_url)
    if url.get_backend_name() != "postgresql" or not (url.database or "").startswith("stockflow_test"):
        raise RuntimeError("Use a dedicated PostgreSQL database named stockflow_test*")
    from sqlalchemy import create_engine, inspect
    probe = create_engine(test_url)
    try:
        if inspect(probe).get_table_names():
            raise RuntimeError("PostgreSQL test database must be empty; create a fresh disposable database")
    finally:
        probe.dispose()
os.environ["DATABASE_URL"] = test_url or "sqlite:///" + str(Path(_tmp.name) / "test.db")
os.environ["JWT_SECRET"] = "test-only-secret-key-not-for-production-123456"
