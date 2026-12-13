"""Export the actual FastAPI OpenAPI schema without contacting a database."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"


def exported_schema() -> bytes:
    os.environ["APP_ENV"] = "test"
    os.environ["CORS_ORIGINS"] = "http://localhost:5173"
    os.environ["DATABASE_URL"] = "postgresql+psycopg://schema:unused@localhost/schema"
    sys.path.insert(0, str(BACKEND))

    from app.main import app

    text = json.dumps(app.openapi(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    return text.encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--write", type=Path, help="Write the schema to this file.")
    action.add_argument("--check", type=Path, help="Check the schema against this file.")
    arguments = parser.parse_args()
    schema = exported_schema()

    if arguments.write is not None:
        destination = arguments.write.resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(schema)
        print(f"Exported OpenAPI schema to {destination.relative_to(ROOT)}")
        return 0

    assert arguments.check is not None
    destination = arguments.check.resolve()
    if not destination.is_file() or destination.read_bytes() != schema:
        print(
            f"OpenAPI drift detected: regenerate {destination.relative_to(ROOT)}.",
            file=sys.stderr,
        )
        return 1
    print("OpenAPI export matches the current FastAPI application.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
