from __future__ import annotations

import copy
import json
import logging
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session
from sqlalchemy.sql import func

from app.models import ElementSignaletique
from app.schemas.elements import ElementImportItem
from app.services.ai_service import AIEnricher, FIELDS

logger = logging.getLogger(__name__)

INTERNAL_LOCALISATION = "_localisation"

HEIGHT_RE = re.compile(r"(\d{3,4})(?:\s*mm)?", re.IGNORECASE)
DIMS_RE = re.compile(r"(\d+)\s*[xX×]\s*(\d+)")

ENV_EXTERIOR_RE = re.compile(
    r"ext[ée]rieur|exterieur|vitrophanie|auvent|fa[çc]ade|totem", re.IGNORECASE
)
MODE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"vitrophanie|vitre|adh[ée]sif.*vitre", re.IGNORECASE), "VITROPHANIE"),
    (re.compile(r"totem|autoportant|poteau.*ancrage", re.IGNORECASE), "AUTOPORTANT"),
    (re.compile(r"plafond|suspension", re.IGNORECASE), "SUSPENDU"),
    (re.compile(r"\bsol\b", re.IGNORECASE), "SOL"),
    (re.compile(r"fa[çc]ade", re.IGNORECASE), "FACADE"),
    (re.compile(r"main courante", re.IGNORECASE), "MAIN_COURANTE"),
]

ELEMENT_COLUMNS = {
    column.name for column in ElementSignaletique.__table__.columns
}


def flatten(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    if isinstance(value, dict):
        parts = [flatten(item) for item in value.values()]
        joined = " ; ".join(part for part in parts if part)
        return joined or None
    if isinstance(value, (list, tuple, set)):
        parts = [flatten(item) for item in value]
        joined = " ; ".join(part for part in parts if part)
        return joined or None
    return str(value)


def support_value(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value.strip() or None
    try:
        return json.dumps(value, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(value)


def parse_dimensions(specs: dict[str, Any]) -> dict[str, Any]:
    raw = specs.get("dimensions")
    if isinstance(raw, dict) and raw:
        return copy.deepcopy(raw)
    alt = specs.get("dimensions_mm")
    if isinstance(alt, dict) and alt:
        return copy.deepcopy(alt)
    if alt not in (None, ""):
        text = str(alt).strip()
        result: dict[str, Any] = {"brut": text}
        match = DIMS_RE.search(text)
        if match:
            result["largeur_mm"] = int(match.group(1))
            result["hauteur_mm"] = int(match.group(2))
        return result
    return {}


def map_item(item: dict[str, Any]) -> dict[str, Any]:
    numero = str(item.get("numero", "")).strip()
    if not numero:
        raise ValueError("missing numero")
    categorie = str(item.get("categorie") or "").strip()
    titre = str(item.get("titre") or "").strip()
    if not categorie:
        raise ValueError("missing categorie")
    if not titre:
        raise ValueError("missing titre")

    specs = item.get("specifications_techniques") or {}
    if not isinstance(specs, dict):
        specs = {}

    row: dict[str, Any] = {
        "code_element": f"BAT-{numero}",
        "code_support": (str(item["code_support"]).strip() or None)
        if item.get("code_support") not in (None, "")
        else None,
        "categorie": categorie,
        "titre": titre,
        "support_materiau": support_value(specs.get("support")),
        "decoration_standard": flatten(specs.get("decoration")),
        "dimensions_mm": parse_dimensions(specs),
        "typographie_standard": flatten(specs.get("typographie")),
        "fixation_standard": flatten(specs.get("fixation")),
        INTERNAL_LOCALISATION: flatten(specs.get("localisation")) or "",
    }
    row.update(heuristic_enrichment(row))
    return row


def _dimension_height_candidates(dimensions: Any) -> list[int]:
    found: list[int] = []

    def walk(value: Any, key: str = "") -> None:
        if isinstance(value, dict):
            for child_key, child_value in value.items():
                walk(child_value, str(child_key).lower())
        elif isinstance(value, list):
            for child in value:
                walk(child, key)
        elif isinstance(value, (int, float)) or (
            isinstance(value, str) and value.strip().isdigit()
        ):
            if "hauteur_pose" in key or "hauteurs_pose" in key:
                found.append(int(float(value)))

    walk(dimensions)
    return found


def heuristic_enrichment(row: dict[str, Any]) -> dict[str, Any]:
    localisation = str(row.get(INTERNAL_LOCALISATION) or "")
    haystack = " ".join(
        str(row.get(key) or "")
        for key in (
            "titre",
            "categorie",
            "code_support",
            "support_materiau",
            "decoration_standard",
        )
    )
    haystack = f"{haystack} {localisation}".strip()
    lower = haystack.lower()

    environnement = "EXTERIEUR" if ENV_EXTERIOR_RE.search(haystack) else "INTERIEUR"

    mode_haystack = re.sub(r"du\s+sol", " ", haystack, flags=re.IGNORECASE)
    mode_pose = "MURAL"
    for pattern, value in MODE_PATTERNS:
        if pattern.search(mode_haystack):
            mode_pose = value
            break

    hauteur: int | None = None
    for candidate in _dimension_height_candidates(row.get("dimensions_mm")):
        if 800 <= candidate <= 2400:
            hauteur = candidate
            break
    if hauteur is None and localisation:
        for match in HEIGHT_RE.finditer(localisation):
            value = int(match.group(1))
            if 800 <= value <= 2400:
                hauteur = value
                break

    est_modulable = "modulable" in lower

    return {
        "environnement": environnement,
        "mode_pose": mode_pose,
        "hauteur_pose_pmr_mm": hauteur,
        "est_modulable": est_modulable,
    }


def build_rows(document: Any) -> tuple[list[dict[str, Any]], list[str]]:
    rows: list[dict[str, Any]] = []
    errors: list[str] = []
    if not isinstance(document, dict):
        return rows, ["YAML root must be a mapping"]
    items = document.get("bons_a_tirer")
    if not isinstance(items, list):
        return rows, ["Missing 'bons_a_tirer' list"]
    seen: set[str] = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"item #{index + 1}: not a mapping")
            continue
        try:
            row = map_item(item)
        except ValueError as exc:
            errors.append(f"item #{index + 1}: {exc}")
            continue
        code = row["code_element"]
        if code in seen:
            errors.append(f"{code}: duplicate code in YAML")
            continue
        seen.add(code)
        rows.append(row)
    return rows, errors


def apply_ai_enrichment(
    rows: list[dict[str, Any]], enricher: AIEnricher | None, batch_size: int = 8
) -> tuple[list[dict[str, Any]], bool, list[str]]:
    warnings: list[str] = []
    if enricher is None:
        return rows, False, []

    ai_used = False
    for start in range(0, len(rows), batch_size):
        batch = rows[start : start + batch_size]
        context = [
            {
                "code_element": row["code_element"],
                "titre": row["titre"],
                "categorie": row["categorie"],
                "support_materiau": row.get("support_materiau"),
                "decoration_standard": row.get("decoration_standard"),
                "dimensions_mm": row.get("dimensions_mm"),
                "fixation_standard": row.get("fixation_standard"),
                "localisation": row.get(INTERNAL_LOCALISATION),
            }
            for row in batch
        ]
        try:
            enriched = enricher.enrich(context)
        except Exception as exc:  # noqa: BLE001 - never block import
            logger.warning("AI enrichment batch failed: %s", exc)
            warnings.append(
                f"AI batch {start // batch_size + 1} failed ({exc}); deterministic fallback used"
            )
            continue
        if not enriched or len(enriched) != len(batch):
            warnings.append(
                f"AI batch {start // batch_size + 1} returned an invalid payload; deterministic fallback used"
            )
            continue
        ai_used = True
        for row, values in zip(batch, enriched):
            for field in FIELDS:
                if field in values:
                    row[field] = values[field]
    return rows, ai_used, warnings


def clean_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    for row in rows:
        item = {key: value for key, value in row.items() if key in ELEMENT_COLUMNS}
        cleaned.append(item)
    return cleaned


def upsert_rows(
    db: Session,
    rows: list[dict[str, Any]],
    projet_id: int | None = None,
) -> tuple[int, int, list[str], list[ElementImportItem]]:
    """Insère ou met à jour les éléments décrits par le YAML.

    Les éléments créés sont rattachés à `projet_id` (projet à l'origine de
    l'import). Un élément déjà rattaché à un autre projet conserve son
    rattachement : seul un élément encore global est rattaché.
    """
    errors: list[str] = []
    items: list[ElementImportItem] = []
    created = 0
    updated = 0
    if not rows:
        return created, updated, errors, items

    codes = [row["code_element"] for row in rows]
    existing = dict(
        db.execute(
            select(ElementSignaletique.code_element, ElementSignaletique.projet_id).where(
                ElementSignaletique.code_element.in_(codes)
            )
        ).all()
    )

    for row in rows:
        code = row["code_element"]
        existed = code in existing
        values = dict(row)
        if projet_id is not None and not existed:
            values["projet_id"] = projet_id
        elif projet_id is not None and existing.get(code) is None:
            # Élément existant mais encore global : on le rattache au projet.
            values["projet_id"] = projet_id
        try:
            with db.begin_nested():
                statement = pg_insert(ElementSignaletique).values(**values)
                update_columns = {
                    key: getattr(statement.excluded, key)
                    for key in values
                    if key != "code_element" and key in ELEMENT_COLUMNS
                }
                update_columns["updated_at"] = func.now()
                statement = statement.on_conflict_do_update(
                    index_elements=["code_element"], set_=update_columns
                )
                db.execute(statement)
        except Exception as exc:  # noqa: BLE001 - report per-row failure
            logger.warning("Failed to upsert %s: %s", code, exc)
            errors.append(f"{code}: {exc}")
            items.append(ElementImportItem(code_element=code, status="error", message=str(exc)))
            continue
        if existed:
            updated += 1
            items.append(ElementImportItem(code_element=code, status="updated"))
        else:
            created += 1
            existing[code] = projet_id
            items.append(ElementImportItem(code_element=code, status="created"))

    return created, updated, errors, items
