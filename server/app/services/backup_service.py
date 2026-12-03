from __future__ import annotations

import io
import json
import zipfile
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session
from sqlalchemy.sql import text

from app.database import Base
from app.models import ElementSignaletique, Implantation, Plan, Projet  # noqa: F401

BACKUP_FORMAT_VERSION = 1
DUMP_NAME = "dump.json"
MANIFEST_NAME = "manifest.json"


class BackupError(Exception):
    """Erreur métier lors de la création ou de la restauration d'une sauvegarde."""


def _jsonify(value: Any) -> Any:
    if isinstance(value, datetime):
        return {"__type__": "datetime", "value": value.isoformat()}
    if isinstance(value, date):
        return {"__type__": "date", "value": value.isoformat()}
    if isinstance(value, Decimal):
        return {"__type__": "decimal", "value": str(value)}
    if isinstance(value, (bytes, bytearray)):
        return {"__type__": "bytes", "value": bytes(value).hex()}
    return value


def _convert(column, value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, dict) and "__type__" in value:
        kind = value.get("__type__")
        raw = value.get("value")
        if kind == "datetime":
            return datetime.fromisoformat(raw)
        if kind == "date":
            return date.fromisoformat(raw)
        if kind == "decimal":
            return Decimal(raw)
        if kind == "bytes":
            return bytes.fromhex(raw)
        return raw
    python_type = column.type.python_type
    if python_type is datetime:
        return datetime.fromisoformat(str(value))
    if python_type is date:
        return date.fromisoformat(str(value))
    if python_type is Decimal:
        return Decimal(str(value))
    if python_type is bool:
        return bool(value)
    if python_type is int:
        return int(value)
    if python_type is float:
        return float(value)
    if python_type is str:
        return str(value)
    return value


def create_backup(db: Session) -> bytes:
    """Génère une archive ZIP contenant les données de toutes les tables."""
    tables: dict[str, list[dict[str, Any]]] = {}
    counts: dict[str, int] = {}
    for table in Base.metadata.sorted_tables:
        rows = db.execute(select(table)).mappings().all()
        serialized: list[dict[str, Any]] = []
        for row in rows:
            serialized.append({key: _jsonify(value) for key, value in row.items()})
        tables[table.name] = serialized
        counts[table.name] = len(serialized)

    dump = json.dumps({"tables": tables}, ensure_ascii=False, indent=2).encode("utf-8")
    manifest = json.dumps(
        {
            "format_version": BACKUP_FORMAT_VERSION,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "tables": counts,
        },
        ensure_ascii=False,
        indent=2,
    ).encode("utf-8")

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(DUMP_NAME, dump)
        archive.writestr(MANIFEST_NAME, manifest)
    return buffer.getvalue()


def restore_backup(db: Session, archive_bytes: bytes) -> dict[str, int]:
    """Restaure le contenu de la base à partir d'une archive ZIP de sauvegarde."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(archive_bytes))
    except zipfile.BadZipFile as exc:
        raise BackupError("Le fichier fourni n'est pas une archive ZIP valide.") from exc

    names = archive.namelist()
    if DUMP_NAME not in names:
        raise BackupError(
            f"Archive invalide : le fichier '{DUMP_NAME}' est introuvable dans le ZIP."
        )

    if MANIFEST_NAME in names:
        try:
            manifest = json.loads(archive.read(MANIFEST_NAME).decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise BackupError("Manifeste de sauvegarde illisible.") from exc
        version = manifest.get("format_version")
        if version != BACKUP_FORMAT_VERSION:
            raise BackupError(
                f"Format de sauvegarde non pris en charge (version {version})."
            )

    try:
        payload = json.loads(archive.read(DUMP_NAME).decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise BackupError("Fichier de sauvegarde illisible.") from exc

    tables_data = payload.get("tables")
    if not isinstance(tables_data, dict):
        raise BackupError("Fichier de sauvegarde invalide : tables manquantes.")

    restored: dict[str, int] = {}
    ordered_tables = list(Base.metadata.sorted_tables)
    known_tables = {table.name for table in ordered_tables}

    for table in reversed(ordered_tables):
        db.execute(delete(table))
    db.flush()

    for table in ordered_tables:
        rows = tables_data.get(table.name, [])
        if not isinstance(rows, list):
            raise BackupError(f"Table '{table.name}' : données invalides dans la sauvegarde.")
        columns = {column.name: column for column in table.columns}
        inserted = 0
        for row in rows:
            if not isinstance(row, dict):
                raise BackupError(f"Table '{table.name}' : ligne invalide.")
            payload_row = {
                name: _convert(columns[name], value)
                for name, value in row.items()
                if name in columns
            }
            db.execute(insert(table).values(**payload_row))
            inserted += 1
        restored[table.name] = inserted
        db.flush()

    for table in ordered_tables:
        if "id" in table.columns:
            db.execute(
                text(
                    f"SELECT setval(pg_get_serial_sequence(:table_name, 'id'), "
                    f"COALESCE((SELECT MAX(id) FROM \"{table.name}\"), 1), true)"
                ),
                {"table_name": table.name},
            )
    db.commit()

    for name in tables_data:
        if name not in known_tables:
            restored[name] = 0
    return restored
