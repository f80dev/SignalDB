"""Génération d'implantations à partir du prompt `add_elements.md` et de DeepSeek.

Le prompt est lu depuis le fichier `app/add_elements.md`. Tous les champs entre
accolades (`{{nom}}`) sont remplacés par :
- `{{plan_base64}}`    : le plan (image PNG) encodé en base64
- `{{csv_elements}}`   : la liste CSV des éléments de signalétique
- `{{type_batiment}}`  : le type de bâtiment du projet

La réponse YAML de l'IA est ensuite convertie en lignes d'implantation.
"""

from __future__ import annotations

import base64
import csv
import io
import logging
import re
from pathlib import Path
from typing import Any, Iterable, Sequence

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ElementSignaletique, Plan, Projet

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).resolve().parent.parent / "add_elements.md"

PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z0-9_]+)\s*\}\}")

CSV_COLUMNS = (
    "code_element",
    "code_support",
    "categorie",
    "titre",
    "environnement",
    "mode_pose",
    "dimensions_mm",
    "hauteur_pose_pmr_mm",
    "est_modulable",
)

REFERENCE_KEYS = ("reference", "code_element", "reference_element", "code", "element")
OBJECTIF_KEYS = ("objectif", "objectif_orientation", "orientation_objective")
JUSTIFICATION_KEYS = ("justification", "justification_emplacement", "commentaire")
HEIGHT_KEYS = ("hauteur_mm", "hauteur", "hauteur_pose_mm", "hauteur_pose", "hauteur_pose_reelle_mm")
ANGLE_KEYS = ("orientation_deg", "orientation", "angle_deg", "angle")
X_KEYS = ("position_x_pct", "position_x", "x_pct", "x")
Y_KEYS = ("position_y_pct", "position_y", "y_pct", "y")

LIST_KEYS = (
    "signaletique",
    "implantations",
    "elements",
    "elements_implantation",
    "items",
    "resultats",
)


class AiGenerationError(RuntimeError):
    """Erreur métier lors de la génération des implantations par IA."""


# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------


def load_template(path: Path | None = None) -> str:
    target = path or PROMPT_PATH
    try:
        return target.read_text(encoding="utf-8")
    except OSError as exc:  # pragma: no cover - depends on the deployment
        raise AiGenerationError(f"prompt introuvable: {target}") from exc


def render_template(template: str, values: dict[str, Any]) -> str:
    """Remplace chaque `{{champ}}` par sa valeur (les champs inconnus restent vides)."""

    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        value = values.get(key)
        return "" if value is None else str(value)

    return PLACEHOLDER_RE.sub(replace, template)


# ---------------------------------------------------------------------------
# Entrées
# ---------------------------------------------------------------------------


def build_elements_csv(elements: Iterable[ElementSignaletique]) -> str:
    """Sérialise le catalogue d'éléments au format CSV."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    for element in elements:
        dimensions = element.dimensions_mm
        if isinstance(dimensions, dict):
            dimensions_text = "; ".join(
                f"{key}={value}" for key, value in dimensions.items() if value is not None
            )
        elif dimensions is None:
            dimensions_text = ""
        else:
            dimensions_text = str(dimensions)
        writer.writerow(
            [
                element.code_element,
                element.code_support or "",
                element.categorie or "",
                element.titre or "",
                element.environnement or "",
                element.mode_pose or "",
                dimensions_text,
                "" if element.hauteur_pose_pmr_mm is None else element.hauteur_pose_pmr_mm,
                "" if element.est_modulable is None else bool(element.est_modulable),
            ]
        )
    return buffer.getvalue()


def plan_to_base64(plan: Plan, max_width_px: int = 1600) -> str:
    """Encode l'image du plan en base64 (data URL), réduite pour tenir dans le contexte."""
    from app.services.svg_export import read_plan_background

    data = read_plan_background(plan, max_width_px=max_width_px)
    if not data:
        raise AiGenerationError(
            f"image du plan introuvable pour le plan {plan.code_plan}"
        )
    encoded = base64.b64encode(data).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def build_prompt(
    *,
    plan_base64: str,
    csv_elements: str,
    type_batiment: str | None,
    template: str | None = None,
) -> str:
    base = template if template is not None else load_template()
    return render_template(
        base,
        {
            "plan_base64": plan_base64,
            "csv_elements": csv_elements,
            "type_batiment": type_batiment or "",
        },
    )


def build_prompt_without_image(
    *,
    csv_elements: str,
    type_batiment: str | None,
    template: str | None = None,
    image_mention: str = "",
) -> str:
    """Variante du prompt sans l'image en base64 (mode manuel, ou image jointe)."""
    base = template if template is not None else load_template()
    return render_template(
        base,
        {
            "plan_base64": image_mention,
            "csv_elements": csv_elements,
            "type_batiment": type_batiment or "",
        },
    )


# ---------------------------------------------------------------------------
# Appel au modèle
# ---------------------------------------------------------------------------


def call_deepseek(
    prompt: str, *, api_key: str, model: str, base_url: str = "https://api.deepseek.com"
) -> str:
    """Appelle DeepSeek et renvoie le contenu textuel de la réponse."""
    if not api_key.strip():
        raise AiGenerationError("clé API DeepSeek non configurée (DEEPSEEK_API_KEY)")

    from openai import OpenAI

    client = OpenAI(api_key=api_key.strip(), base_url=base_url)
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
        )
    except Exception as exc:  # noqa: BLE001 - erro translated to HTTP error
        raise AiGenerationError(f"appel DeepSeek échoué: {exc}") from exc
    return response.choices[0].message.content or ""


def call_claude(
    prompt: str,
    *,
    api_key: str,
    model: str,
    plan_base64: str | None = None,
    max_tokens: int = 8192,
) -> str:
    """Appelle Claude (Anthropic) et renvoie le contenu textuel de la réponse.

    Le plan est transmis comme bloc image (le modèle est compatible vision).
    """
    if not api_key.strip():
        raise AiGenerationError("clé API Anthropic non configurée (ANTHROPIC_API_KEY)")

    import anthropic

    content: list[dict[str, Any]] = []
    image_data: str | None = None
    if plan_base64:
        image_data = plan_base64.split(",", 1)[1] if plan_base64.startswith("data:") else plan_base64
    if image_data:
        content.append(
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/png",
                    "data": image_data,
                },
            }
        )
    content.append({"type": "text", "text": prompt})

    client = anthropic.Anthropic(api_key=api_key.strip())
    try:
        response = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": content}],
        )
    except Exception as exc:  # noqa: BLE001 - erreur traduite en erreur HTTP
        raise AiGenerationError(f"appel Claude échoué: {exc}") from exc

    parts = [
        block.text
        for block in response.content
        if getattr(block, "type", "") == "text" and getattr(block, "text", "")
    ]
    return "".join(parts)


# ---------------------------------------------------------------------------
# Lecture du YAML retourné
# ---------------------------------------------------------------------------


def _strip_code_fence(content: str) -> str:
    text = (content or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:yaml|yml)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def parse_yaml_response(content: str) -> list[dict[str, Any]]:
    """Parse le YAML retourné par l'IA et renvoie la liste des éléments."""
    text = _strip_code_fence(content)
    if not text:
        raise AiGenerationError("réponse YAML vide")
    try:
        document = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise AiGenerationError(f"YAML invalide: {exc}") from exc

    items: Any = document
    if isinstance(document, dict):
        for key in LIST_KEYS:
            if isinstance(document.get(key), list):
                items = document[key]
                break
        else:
            # Mapping unique ou structure inattendue : on accepte les listes
            # de mappings comme racines directes.
            if not document:
                raise AiGenerationError("YAML vide")
            items = [document]

    if not isinstance(items, list):
        raise AiGenerationError("structure YAML inattendue (liste attendue)")

    normalized: list[dict[str, Any]] = []
    for entry in items:
        if not isinstance(entry, dict):
            continue
        normalized.append(entry)
    return normalized


def _pick(item: dict[str, Any], keys: Sequence[str]) -> Any:
    for key in keys:
        if key in item and item[key] not in (None, ""):
            return item[key]
    return None


def _as_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", ".")
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    if not match:
        return None
    return float(match.group(0))


def _as_int(value: Any) -> int | None:
    number = _as_float(value)
    if number is None:
        return None
    return int(round(number))


def normalize_item(item: dict[str, Any]) -> dict[str, Any] | None:
    """Normalise un élément YAML en champs exploitables par la table implantation."""
    reference = _pick(item, REFERENCE_KEYS)
    if reference is None:
        return None

    x_pct = _as_float(_pick(item, X_KEYS))
    y_pct = _as_float(_pick(item, Y_KEYS))
    if x_pct is None or y_pct is None:
        position = item.get("position")
        if isinstance(position, dict):
            x_pct = x_pct if x_pct is not None else _as_float(_pick(position, X_KEYS))
            y_pct = y_pct if y_pct is not None else _as_float(_pick(position, Y_KEYS))
        elif isinstance(position, (list, tuple)) and len(position) == 2:
            x_pct = x_pct if x_pct is not None else _as_float(position[0])
            y_pct = y_pct if y_pct is not None else _as_float(position[1])

    return {
        "reference": str(reference).strip(),
        "objectif": str(_pick(item, OBJECTIF_KEYS) or "").strip() or None,
        "justification": str(_pick(item, JUSTIFICATION_KEYS) or "").strip() or None,
        "position_x_pct": x_pct,
        "position_y_pct": y_pct,
        "hauteur_mm": _as_int(_pick(item, HEIGHT_KEYS)),
        "orientation_deg": _as_float(_pick(item, ANGLE_KEYS)),
    }


def match_element(
    reference: str, elements_by_code: dict[str, ElementSignaletique]
) -> ElementSignaletique | None:
    """Retrouve un élément à partir de sa référence (tolérance à la casse/espaces)."""
    key = re.sub(r"\s+", "", (reference or "")).upper()
    return elements_by_code.get(key)


def build_elements_index(
    elements: Iterable[ElementSignaletique],
) -> dict[str, ElementSignaletique]:
    index: dict[str, ElementSignaletique] = {}
    for element in elements:
        index.setdefault(re.sub(r"\s+", "", element.code_element or "").upper(), element)
    return index


def load_catalogue(db: Session) -> list[ElementSignaletique]:
    return list(
        db.scalars(select(ElementSignaletique).order_by(ElementSignaletique.code_element)).all()
    )


def percent_to_pixels(
    x_pct: float | None, y_pct: float | None, plan: Plan
) -> tuple[float | None, float | None]:
    """Convertit des pourcentages du plan en pixels (unités de coord_x/coord_y)."""
    from app.services.svg_export import plan_emprise

    width_px, height_px, _dpi = plan_emprise(plan)
    x = None if x_pct is None else max(0.0, min(100.0, x_pct)) / 100.0 * width_px
    y = None if y_pct is None else max(0.0, min(100.0, y_pct)) / 100.0 * height_px
    return x, y
