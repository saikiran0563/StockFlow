import os, tempfile
from pathlib import Path
# A dedicated throwaway database; never run against a configured application DB.
_tmp=tempfile.TemporaryDirectory()
os.environ['DATABASE_URL']='sqlite:///'+str(Path(_tmp.name)/'test.db')
os.environ['JWT_SECRET']='test-only-secret-key-not-for-production-123456'
