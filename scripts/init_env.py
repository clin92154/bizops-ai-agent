"""Generate local secrets without printing or overwriting an existing .env."""
import argparse
from pathlib import Path
import secrets
import os

parser = argparse.ArgumentParser()
parser.add_argument("--test", action="store_true", help="use isolated test database name")
parser.add_argument("--output", choices=[".env", ".env.test"], default=".env")
args = parser.parse_args()
path = Path(__file__).resolve().parents[1] / args.output
content = [f"APP_ENV={'test' if args.test else 'development'}", f"DB_NAME={'bizops_test' if args.test else 'bizops_dev'}", f"BACKEND_PORT={8001 if args.output == '.env.test' else 8000}"]
for key in ("MIGRATION_DB_PASSWORD", "IDENTITY_DB_PASSWORD", "READER_DB_PASSWORD", "RUNTIME_DB_PASSWORD", "MCP_SECRET", "INGEST_DB_PASSWORD", "JWT_SECRET", "DEMO_PASSWORD"):
    content.append(f"{key}={secrets.token_urlsafe(36)}")
content.append("LLM_PROVIDER=fake")
fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
with os.fdopen(fd, "w", encoding="utf-8") as f:
    f.write("\n".join(content) + "\n")
print(f"Created {args.output}; secrets were not printed. Keep it private.")
