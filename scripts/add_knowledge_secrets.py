"""Add missing local v0.4 credentials only."""
from pathlib import Path
import secrets
import sys

if sys.argv[1:] not in ([], ["--test"]):
    raise SystemExit("Usage: python scripts/add_knowledge_secrets.py [--test]")
path = Path(__file__).resolve().parents[1] / (".env.test" if sys.argv[1:] else ".env")
lines = path.read_text().splitlines()
if not {"APP_ENV=test", "APP_ENV=development"}.intersection(lines):
    raise SystemExit("Local development/test only")
path.chmod(0o600)
with path.open("a") as f:
    for key in ("MCP_SECRET", "INGEST_DB_PASSWORD"):
        if not any(line.startswith(key + "=") for line in lines):
            f.write(f"\n{key}={secrets.token_urlsafe(36)}\n")
