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
INTERNAL_DETAILED = "_detailed"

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

# Clés acceptées à la racine d'un document YAML/JSON d'import.
ROOT_ITEM_KEYS = (
    "bons_a_tirer",
    "elements",
    "elements_signaletique",
    "signaletique",
    "catalogue",
)

# Environnement décrit par le format détaillé.
DETAILED_ENVIRONNEMENTS = {
    "exterieur": "EXTERIEUR",
    "exterieure": "EXTERIEUR",
    "outside": "EXTERIEUR",
    "interieur": "INTERIEUR",
    "interieure": "INTERIEUR",
    "inside": "INTERIEUR",
    "mixte": "MIXTE",
    "exterieur et interieur": "MIXTE",
    "exterieur / interieur": "MIXTE",
}

# Type d'éclairage décrit par le format détaillé.
DETAILED_ECLAIRAGES = {
    "aucun": "AUCUN",
    "none": "AUCUN",
    "sans eclairage": "AUCUN",
    "retro": "RETROECLAIRE_LED",
    "retro eclaire": "RETROECLAIRE_LED",
    "retro eclairage": "RETROECLAIRE_LED",
    "face": "ECLAIRE_FACE",
    "eclaire face": "ECLAIRE_FACE",
    "tranche": "ECLAIRE_TRANCHE",
    "eclaire tranche": "ECLAIRE_TRANCHE",
    "ecran": "ECRAN_DYNAMIQUE",
    "dynamique": "ECRAN_DYNAMIQUE",
}

# Nombre de faces déduit du libellé du format détaillé.
DETAILED_FACES = {
    "simple": 1,
    "simple_face": 1,
    "face_unique": 1,
    "une_face": 1,
    "double": 2,
    "double_face": 2,
    "deux_faces": 2,
    "trois": 3,
    "trois_faces": 3,
    "quadruple": 4,
    "quadruple_face": 4,
}

# Valeurs de `categorie` trop génériques : la famille est alors plus parlante.
GENERIC_CATEGORIES = {
    "exterieur",
    "exterieure",
    "exterieurs",
    "interieur",
    "interieure",
    "mixe",
    "mixte",
    "signaletique",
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


def _clean_str(value: Any, limit: int | None = None) -> str | None:
    """Renvoie une chaîne non vide (tronquée), ou ``None``."""
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    if not text:
        return None
    return text[:limit] if limit else text


def _clean_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _clean_bool(value: Any) -> bool | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in ("true", "1", "oui", "yes", "vrai")


def _section(item: dict[str, Any], key: str) -> dict[str, Any]:
    value = item.get(key)
    if isinstance(value, dict):
        return value
    return {}


def is_detailed_item(item: dict[str, Any]) -> bool:
    """Vrai si l'élément suit le format « signalétique détaillée ».

    Le format détaillé décrit un élément avec les sections ``technique``,
    ``graphisme``, ``accessibilite_normes`` et ``source_pdf`` ; le format
    historique (``bons_a_tirer``) utilise ``numero`` et
    ``specifications_techniques``.
    """
    if "specifications_techniques" in item or "numero" in item:
        return False
    return any(
        key in item
        for key in ("technique", "graphisme", "accessibilite_normes", "source_pdf")
    ) or ("nom" in item and "code" in item)


def map_detailed_item(item: dict[str, Any]) -> dict[str, Any]:
    """Convertit un élément du format détaillé en ligne d'import.

    Le format détaillé est plus riche que le format ``bons_a_tirer`` : chaque
    section est repliée dans la colonne du modèle qui la porte, et les
    informations non modélisées (description, source PDF, normes) sont
    conservées dans ``specs_structure``.
    """
    code = _clean_str(item.get("code") or item.get("code_element"), 60)
    if not code:
        raise ValueError("missing code")
    nom = _clean_str(item.get("nom") or item.get("titre"), 255)
    if not nom:
        raise ValueError("missing nom")

    technique = _section(item, "technique")
    graphisme = _section(item, "graphisme")
    accessibilite = _section(item, "accessibilite_normes")
    source_pdf = _section(item, "source_pdf")

    famille = _clean_str(item.get("famille"), 120)
    categorie_brute = _clean_str(item.get("categorie"), 120)
    categorie = categorie_brute or famille or "Signalétique"
    if famille and categorie_brute and categorie_brute.lower() in GENERIC_CATEGORIES:
        categorie = famille

    environnement = None
    emplacement = _clean_str(item.get("emplacement"))
    if emplacement:
        environnement = DETAILED_ENVIRONNEMENTS.get(emplacement.lower())
    if environnement is None:
        valeur = _clean_str(item.get("environnement"))
        if valeur:
            environnement = DETAILED_ENVIRONNEMENTS.get(valeur.lower())

    type_eclairage = None
    eclairage = _clean_str(technique.get("eclairage"))
    if eclairage:
        type_eclairage = DETAILED_ECLAIRAGES.get(eclairage.lower())
        if type_eclairage is None:
            lowered = eclairage.lower()
            for key, value in DETAILED_ECLAIRAGES.items():
                if key in lowered:
                    type_eclairage = value
                    break

    nombre_faces = None
    faces = _clean_str(technique.get("faces"))
    if faces:
        key = faces.lower().replace(" ", "_").replace("-", "_")
        nombre_faces = DETAILED_FACES.get(key)
        if nombre_faces is None:
            for name, count in DETAILED_FACES.items():
                if name in key:
                    nombre_faces = count
                    break

    couleur_texte = None
    couleurs_ref: list[dict[str, Any]] = []
    couleurs = graphisme.get("couleurs")
    if isinstance(couleurs, list):
        parts = []
        for couleur in couleurs:
            if not isinstance(couleur, dict):
                continue
            zone = _clean_str(couleur.get("zone"))
            reference = _clean_str(couleur.get("reference"))
            if zone and reference:
                parts.append(f"{zone} : {reference}")
            elif reference:
                parts.append(reference)
            if not zone and not reference:
                continue
            entree: dict[str, Any] = {
                "nom": zone,
                "hex": None,
                "reference": reference,
            }
            if reference and reference.startswith("#"):
                entree["hex"] = reference
                entree["reference"] = None
            couleurs_ref.append(entree)
        couleur_texte = " ; ".join(parts) or None

    images_ref: list[dict[str, Any]] = []
    images = graphisme.get("images")
    if isinstance(images, list):
        for image in images:
            if not isinstance(image, dict):
                continue
            nom_image = _clean_str(image.get("nom"), 120)
            chemin = _clean_str(image.get("chemin"), 500)
            if not nom_image and not chemin:
                continue
            images_ref.append(
                {
                    "nom": nom_image,
                    "chemin": chemin,
                    "format": _clean_str(image.get("format"), 20),
                    "variante": _clean_str(image.get("variante"), 60),
                }
            )

    decoration_parts = [
        _clean_str(technique.get("finition")),
        _clean_str(graphisme.get("procede_marquage")),
        couleur_texte,
    ]
    decoration = " ; ".join(part for part in decoration_parts if part) or None

    dimensions = item.get("dimensions")
    if isinstance(dimensions, dict) and dimensions:
        dimensions = {
            str(key): value for key, value in dimensions.items() if value is not None
        }
    else:
        dimensions = parse_dimensions(item)

    specs_structure: dict[str, Any] = {}
    if famille:
        specs_structure["famille"] = famille
    description = _clean_str(item.get("description"))
    if description:
        specs_structure["description"] = description
    description_support = _clean_str(item.get("description_support"), 4000) or description
    if description_support:
        specs_structure["description_support"] = description_support
    if technique:
        specs_structure["technique"] = technique
    if graphisme:
        specs_structure["graphisme"] = graphisme
    if accessibilite:
        specs_structure["accessibilite_normes"] = accessibilite
    if source_pdf:
        specs_structure["source_pdf"] = source_pdf
    norms = accessibilite.get("normes_references")
    if isinstance(norms, list):
        specs_structure["normes_references"] = norms

    modulaire = _clean_bool(technique.get("modularite"))
    hauteur_pose = _clean_int(accessibilite.get("hauteur_pose_axe_mm"))

    row: dict[str, Any] = {
        "code_element": code,
        "code_support": _clean_str(item.get("code_support"), 30),
        "categorie": categorie[:120],
        "titre": nom,
        "support_materiau": _clean_str(technique.get("materiau_principal")),
        "decoration_standard": decoration,
        "dimensions_mm": dimensions,
        "typographie_standard": _clean_str(graphisme.get("typographie"), 120),
        "fixation_standard": _clean_str(technique.get("mode_fixation")),
        "description_support": description_support,
        "couleurs_ref": couleurs_ref or None,
        "images_ref": images_ref or None,
        "nombre_faces": nombre_faces,
        "est_modulable": modulaire,
        "type_eclairage": type_eclairage,
        "hauteur_pose_pmr_mm": hauteur_pose,
        "hauteur_caractere_min_mm": _clean_int(graphisme.get("hauteur_caracteres_mm")),
        "contraste_min_pct": _clean_int(accessibilite.get("contraste_visuel")),
        "braille_obligatoire": _clean_bool(accessibilite.get("braille")),
        "relief_tactile": _clean_bool(accessibilite.get("relief_tactile")),
        "specs_structure": specs_structure or None,
        INTERNAL_LOCALISATION: " ".join(
            part
            for part in (
                categorie,
                famille or "",
                description or "",
                _clean_str(technique.get("mode_fixation")) or "",
            )
            if part
        ),
        INTERNAL_DETAILED: True,
    }
    row.update(heuristic_enrichment(row))
    # Les valeurs explicites du format détaillé priment sur les heuristiques.
    if environnement:
        row["environnement"] = environnement
    if modulaire is not None:
        row["est_modulable"] = modulaire
    if hauteur_pose is not None:
        row["hauteur_pose_pmr_mm"] = hauteur_pose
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


def extract_items(document: Any) -> list[Any] | None:
    """Retrouve la liste d'éléments dans un document YAML/JSON.

    Trois écritures sont acceptées :
    - ``{"bons_a_tirer": [...]}`` (format historique) ;
    - ``{"elements": [...]}`` ou une autre clé racine connue ;
    - une liste d'éléments à la racine, ou un élément unique.
    """
    if isinstance(document, list):
        return document
    if not isinstance(document, dict):
        return None
    for key in ROOT_ITEM_KEYS:
        value = document.get(key)
        if isinstance(value, list):
            return value
    if is_detailed_item(document) or ("titre" in document and "categorie" in document):
        return [document]
    return None


def build_rows(document: Any) -> tuple[list[dict[str, Any]], list[str]]:
    rows: list[dict[str, Any]] = []
    errors: list[str] = []
    items = extract_items(document)
    if items is None:
        return rows, [
            "Missing list of elements: expected 'bons_a_tirer' (legacy format) "
            "or a list of detailed elements"
        ]
    seen: set[str] = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"item #{index + 1}: not a mapping")
            continue
        try:
            if is_detailed_item(item):
                row = map_detailed_item(item)
            else:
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
        # Les éléments au format détaillé portent déjà leurs propres valeurs :
        # l'enrichissement IA ne doit pas les écraser.
        batch = [
            row
            for row in rows[start : start + batch_size]
            if not row.get(INTERNAL_DETAILED)
        ]
        if not batch:
            continue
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
