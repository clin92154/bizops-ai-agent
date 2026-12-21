"""Add new development runtime password without replacing existing v0.2 credentials."""
import argparse
import os
from pathlib import Path
import secrets

parser = argparse.ArgumentParser()
parser.add_argument("--env-file", choices=[".env", ".env.test"], default=".env")
args = parser.parse_args()
path = Path(__file__).resolve().parents[1] / args.env_file
with path.open("r+", encoding="utf-8") as f:
    existing = f.read()
    if "APP_ENV=production" in existing:
        raise SystemExit("Production requires administrator provisioning")
    if any(line.startswith("RUNTIME_DB_PASSWORD=") for line in existing.splitlines()):
        raise SystemExit("Runtime setting already present; do not overwrite or rotate")
    f.write("\nRUNTIME_DB_PASSWORD=" + secrets.token_urlsafe(36) + "\nLLM_PROVIDER=fake\n")
os.chmod(path, 0o600)
print("Added runtime secret without displaying it.")
