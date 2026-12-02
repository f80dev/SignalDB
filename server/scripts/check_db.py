"""Read-only connectivity and schema check for SignalDB."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import text

from app.config import settings
from app.database import engine

TABLES = ("projets", "plans", "elements_signaletique", "implantations")
VIEWS = (
    "v_implantations_detail",
    "v_synthese_quantitatif_projet",
    "v_synthese_par_plan",
)


def main() -> int:
    print(f"DATABASE_URL = {settings.database_uri}")
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
            missing: list[str] = []
            for name in (*TABLES, *VIEWS):
                exists = connection.scalar(
                    text("SELECT to_regclass(:name)"), {"name": f"public.{name}"}
                )
                status = "OK" if exists is not None else "MISSING"
                print(f"  {name:36} {status}")
                if exists is None:
                    missing.append(name)
    except Exception as exc:  # noqa: BLE001
        print(f"Database connection failed: {exc}", file=sys.stderr)
        return 2

    if missing:
        print(
            "\nMissing relations: " + ", ".join(missing)
            + "\nApply db/init.sql manually to the target database.",
            file=sys.stderr,
        )
        return 1
    print("\nSchema OK.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
