"""Génération d'une représentation 3D (format OBJ) d'un élément de signalétique.

Le modèle d'IA ne renvoie pas directement un maillage : il décrit l'élément
sous forme d'une « maquette » JSON de primitives (boîtes), à partir des
caractéristiques de l'élément (catégorie, mode de pose, dimensions, matériau,
nombre de faces…). Le serveur convertit cette maquette en OBJ déterministe,
ce qui garantit une géométrie valide et exploitable par le visualiseur.

Si aucun fournisseur IA n'est configuré (ou si l'appel échoue), une maquette
déterministe est déduite des dimensions de l'élément : la fonctionnalité
reste utilisable hors ligne.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

from app.services.ai_settings import AiConfig, get_ai_config
from app.services.element_vision import extract_json

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).resolve().parent.parent / "gen_3d.md"
PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z0-9_]+)\s*\}\}")

MAX_PARTS = 24
MAX_DIMENSION_MM = 20_000
MAX_POSITION_MM = 50_000
MAX_OBJ_BYTES = 2_000_000


def _clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def _as_float(value: Any, default: float = 0.0) -> float:
    if value is None or isinstance(value, bool):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clean_color(value: Any) -> str:
    text = str(value or "").strip()
    match = re.fullmatch(r"#?([0-9a-fA-F]{6})", text)
    if match:
        return "#" + match.group(1).lower()
    return "#d9d9d9"


def _clean_name(value: Any, index: int) -> str:
    text = re.sub(r"[^A-Za-z0-9_]+", "_", str(value or "").strip()).strip("_")
    return (text or f"piece_{index + 1}")[:40]


class Modele3DError(RuntimeError):
    """Erreur métier lors de la génération de la représentation 3D."""


# ---------------------------------------------------------------------------
# Maquette : normalisation
# ---------------------------------------------------------------------------


def normalize_blueprint(payload: Any) -> list[dict[str, Any]]:
    """Normalise la réponse du modèle en primitives exploitables.

    Les dimensions sont bornées, les positions recentrées sur l'élément et les
    couleurs ramenées à des codes hexadécimaux valides.
    """
    if isinstance(payload, dict):
        parts = payload.get("parts")
        if parts is None:
            parts = payload.get("pieces") or payload.get("primitives")
    else:
        parts = payload
    if not isinstance(parts, list) or not parts:
        raise Modele3DError("maquette 3D vide ou illisible")

    cleaned: list[dict[str, Any]] = []
    for index, entry in enumerate(parts[:MAX_PARTS]):
        if not isinstance(entry, dict):
            continue
        largeur = _clamp(_as_float(entry.get("largeur_mm")), 1.0, MAX_DIMENSION_MM)
        hauteur = _clamp(_as_float(entry.get("hauteur_mm")), 1.0, MAX_DIMENSION_MM)
        profondeur = _clamp(_as_float(entry.get("profondeur_mm")), 1.0, MAX_DIMENSION_MM)
        cleaned.append(
            {
                "nom": _clean_name(entry.get("nom"), index),
                "largeur_mm": round(largeur, 2),
                "hauteur_mm": round(hauteur, 2),
                "profondeur_mm": round(profondeur, 2),
                "x_mm": round(_clamp(_as_float(entry.get("x_mm")), -MAX_POSITION_MM, MAX_POSITION_MM), 2),
                "y_mm": round(_clamp(_as_float(entry.get("y_mm")), 0.0, MAX_POSITION_MM), 2),
                "z_mm": round(_clamp(_as_float(entry.get("z_mm")), -MAX_POSITION_MM, MAX_POSITION_MM), 2),
                "couleur": _clean_color(entry.get("couleur")),
            }
        )
    if not cleaned:
        raise Modele3DError("maquette 3D sans primitive exploitable")
    return cleaned


def fallback_blueprint(element: Any) -> list[dict[str, Any]]:
    """Maquette déterministe déduite des dimensions de l'élément.

    Utilisée quand l'IA n'est pas configurée ou que sa réponse est inexploitable.
    La géométrie dépend du mode de pose : totem planté au sol, drapeau,
    panneau mural, bandeau suspendu…
    """
    dimensions = getattr(element, "dimensions_mm", None)
    width = height = depth = None
    if isinstance(dimensions, dict):
        for key in ("largeur_mm", "width_mm", "largeur", "largeur_totale_mm"):
            if dimensions.get(key) is not None:
                width = _as_float(dimensions[key])
                break
        for key in ("hauteur_mm", "height_mm", "hauteur", "hauteur_pose_mm"):
            if dimensions.get(key) is not None:
                height = _as_float(dimensions[key])
                break
        for key in ("profondeur_mm", "depth_mm", "profondeur"):
            if dimensions.get(key) is not None:
                depth = _as_float(dimensions[key])
                break
    elif isinstance(dimensions, list) and dimensions:
        values = [_as_float(value) for value in dimensions[:3]]
        width = values[0] if values else None
        height = values[1] if len(values) > 1 else None
        depth = values[2] if len(values) > 2 else None

    mode = str(getattr(element, "mode_pose", "") or "").upper()
    nombre_faces = int(getattr(element, "nombre_faces", 1) or 1)
    pose_pmr = _as_float(getattr(element, "hauteur_pose_pmr_mm", None), 0.0)

    # Totem ou panneau autoportant : Volume vertical planté au sol.
    if mode in ("AUTOPORTANT", "SOL"):
        width = width or 600.0
        height = height or 2000.0
        depth = depth or 120.0
        parts = [
            {
                "nom": "totem",
                "largeur_mm": width,
                "hauteur_mm": height,
                "profondeur_mm": depth,
                "x_mm": 0.0,
                "y_mm": height / 2,
                "z_mm": 0.0,
                "couleur": "#f2f2f2",
            },
            {
                "nom": "platine_ancrage",
                "largeur_mm": width * 0.8,
                "hauteur_mm": 40.0,
                "profondeur_mm": depth * 1.5,
                "x_mm": 0.0,
                "y_mm": 20.0,
                "z_mm": 0.0,
                "couleur": "#9e9e9e",
            },
        ]
        return normalize_blueprint({"parts": parts})

    # Drapeau : mât + tissu déployé.
    if mode == "DRAPEAU":
        width = width or 1500.0
        height = height or 900.0
        depth = depth or 30.0
        pole = max(120.0, height * 1.4)
        parts = [
            {
                "nom": "mat",
                "largeur_mm": 40.0,
                "hauteur_mm": pole,
                "profondeur_mm": 40.0,
                "x_mm": -width / 2,
                "y_mm": pole / 2,
                "z_mm": 0.0,
                "couleur": "#b0b0b0",
            },
            {
                "nom": "tissu",
                "largeur_mm": width,
                "hauteur_mm": height,
                "profondeur_mm": depth,
                "x_mm": width / 2,
                "y_mm": pole - height / 2,
                "z_mm": 0.0,
                "couleur": "#1b5ea8",
            },
        ]
        return normalize_blueprint({"parts": parts})

    # Bandeau suspendu ou plafond : plat horizontal porté par des tiges.
    if mode in ("SUSPENDU", "PLAFOND"):
        width = width or 1200.0
        height = height or 300.0
        depth = depth or 60.0
        top = pose_pmr or 2500.0
        parts = [
            {
                "nom": "bandeau",
                "largeur_mm": width,
                "hauteur_mm": height,
                "profondeur_mm": depth,
                "x_mm": 0.0,
                "y_mm": top,
                "z_mm": 0.0,
                "couleur": "#f2f2f2",
            }
        ]
        for index, ratio in enumerate((-0.35, 0.35), start=1):
            parts.append(
                {
                    "nom": f"tige_{index}",
                    "largeur_mm": 12.0,
                    "hauteur_mm": max(top - height / 2, 50.0),
                    "profondeur_mm": 12.0,
                    "x_mm": width * ratio,
                    "y_mm": top + max(top - height / 2, 50.0) / 2,
                    "z_mm": 0.0,
                    "couleur": "#9e9e9e",
                }
            )
        return normalize_blueprint({"parts": parts})

    # Panneau mural, vitrophanie, façade : plat vertical appliqué au mur.
    width = width or 600.0
    height = height or 400.0
    depth = depth or 20.0
    centre = pose_pmr or max(height / 2, 50.0)
    parts = [
        {
            "nom": "panneau",
            "largeur_mm": width,
            "hauteur_mm": height,
            "profondeur_mm": depth,
            "x_mm": 0.0,
            "y_mm": centre,
            "z_mm": 0.0,
            "couleur": "#f5f5f5",
        }
    ]
    if nombre_faces > 1:
        parts.append(
            {
                "nom": "face_arriere",
                "largeur_mm": width * 0.98,
                "hauteur_mm": height * 0.98,
                "profondeur_mm": depth,
                "x_mm": 0.0,
                "y_mm": centre,
                "z_mm": -depth * 0.9,
                "couleur": "#e0e0e0",
            }
        )
    return normalize_blueprint({"parts": parts})


# ---------------------------------------------------------------------------
# Conversion en OBJ
# ---------------------------------------------------------------------------


def _box_vertices(part: dict[str, Any]) -> list[tuple[float, float, float]]:
    """Huit sommets d'une boîte, exprimés en mètres."""
    hx = part["largeur_mm"] / 2000.0
    hy = part["hauteur_mm"] / 2000.0
    hz = part["profondeur_mm"] / 2000.0
    cx = part["x_mm"] / 1000.0
    cy = part["y_mm"] / 1000.0
    cz = part["z_mm"] / 1000.0
    return [
        (cx - hx, cy - hy, cz - hz),
        (cx + hx, cy - hy, cz - hz),
        (cx + hx, cy + hy, cz - hz),
        (cx - hx, cy + hy, cz - hz),
        (cx - hx, cy - hy, cz + hz),
        (cx + hx, cy - hy, cz + hz),
        (cx + hx, cy + hy, cz + hz),
        (cx - hx, cy + hy, cz + hz),
    ]


# Faces en indices 1-based (format OBJ) : 6 quads, orientés vers l'extérieur.
_FACES = (
    (1, 4, 3, 2),  # arrière
    (5, 6, 7, 8),  # avant
    (1, 2, 6, 5),  # dessous
    (2, 3, 7, 6),  # droite
    (3, 4, 8, 7),  # dessus
    (4, 1, 5, 8),  # gauche
)


def build_obj(parts: list[dict[str, Any]], *, code_element: str = "") -> tuple[str, dict[str, str]]:
    """Convertit une maquette en fichier OBJ et renvoie (obj, palette)."""
    lines: list[str] = ["# Représentation 3D générée par SignalDB"]
    if code_element:
        lines.append(f"# element: {code_element}")
    lines.append("o signaletique")
    palette: dict[str, str] = {}
    offset = 0

    for part in parts:
        vertices = _box_vertices(part)
        name = part["nom"]
        palette[name] = part["couleur"]
        lines.append(f"g {name}")
        for x, y, z in vertices:
            lines.append(f"v {x:.4f} {y:.4f} {z:.4f}")
        for face in _FACES:
            indices = " ".join(str(offset + index) for index in face)
            lines.append(f"f {indices}")
        offset += len(vertices)

    obj = "\n".join(lines) + "\n"
    if len(obj.encode("utf-8")) > MAX_OBJ_BYTES:
        raise Modele3DError("maquette 3D trop volumineuse")
    return obj, palette


# ---------------------------------------------------------------------------
# Appels au modèle
# ---------------------------------------------------------------------------


def load_template(path: Path | None = None) -> str:
    """Lit le prompt `gen_3d.md`."""
    target = path or PROMPT_PATH
    try:
        return target.read_text(encoding="utf-8")
    except OSError as exc:  # pragma: no cover - dépend du déploiement
        raise Modele3DError(f"prompt 3D introuvable: {target}") from exc


def render_template(template: str, values: dict[str, Any]) -> str:
    """Remplace chaque `{{champ}}` par sa valeur (inconnus remplacés par vide)."""

    def replace(match: re.Match[str]) -> str:
        value = values.get(match.group(1))
        return "" if value is None else str(value)

    return PLACEHOLDER_RE.sub(replace, template)


def build_prompt(element: Any) -> str:
    """Construit le prompt `gen_3d.md` décrivant l'élément à modéliser."""
    payload = {
        "code_element": getattr(element, "code_element", ""),
        "titre": getattr(element, "titre", ""),
        "categorie": getattr(element, "categorie", ""),
        "code_support": getattr(element, "code_support", ""),
        "support_materiau": getattr(element, "support_materiau", ""),
        "decoration_standard": getattr(element, "decoration_standard", ""),
        "typographie_standard": getattr(element, "typographie_standard", ""),
        "fixation_standard": getattr(element, "fixation_standard", ""),
        "environnement": getattr(element, "environnement", ""),
        "mode_pose": getattr(element, "mode_pose", ""),
        "nombre_faces": getattr(element, "nombre_faces", 1),
        "dimensions_mm": getattr(element, "dimensions_mm", None),
        "hauteur_pose_pmr_mm": getattr(element, "hauteur_pose_pmr_mm", None),
        "est_modulable": getattr(element, "est_modulable", False),
    }
    return render_template(
        load_template(),
        {"element_json": json.dumps(payload, ensure_ascii=False, indent=2)},
    )


def _call_deepseek(prompt: str, config: AiConfig) -> str:
    api_key = (config.deepseek_api_key or "").strip()
    if not api_key:
        raise Modele3DError("clé API DeepSeek non configurée")
    from openai import OpenAI

    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
    try:
        response = client.chat.completions.create(
            model=config.deepseek_model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0,
        )
    except Exception as exc:  # noqa: BLE001 - erreur traduite en erreur HTTP
        raise Modele3DError(f"appel DeepSeek échoué: {exc}") from exc
    return response.choices[0].message.content or ""


def _call_claude(prompt: str, config: AiConfig) -> str:
    api_key = (config.anthropic_api_key or "").strip()
    if not api_key:
        raise Modele3DError("clé API Anthropic non configurée")
    import anthropic

    client = anthropic.Anthropic(api_key=api_key)
    try:
        response = client.messages.create(
            model=config.anthropic_model,
            max_tokens=4096,
            messages=[{"role": "user", "content": prompt}],
        )
    except Exception as exc:  # noqa: BLE001 - erreur traduite en erreur HTTP
        raise Modele3DError(f"appel Claude échoué: {exc}") from exc
    parts = [
        getattr(block, "text", "")
        for block in response.content
        if getattr(block, "type", "") == "text"
    ]
    return "".join(parts)


def call_model(prompt: str, config: AiConfig | None = None) -> str:
    """Appelle le fournisseur IA configuré et renvoie le texte de la réponse."""
    config = config or get_ai_config()
    provider = (config.ai_provider or "").strip().lower()
    if provider == "deepseek":
        return _call_deepseek(prompt, config)
    if provider == "claude":
        return _call_claude(prompt, config)
    raise Modele3DError(
        "génération 3D indisponible : configurez un fournisseur IA "
        "(DeepSeek ou Claude) dans les paramètres"
    )


# ---------------------------------------------------------------------------
# Point d'entrée
# ---------------------------------------------------------------------------


def _provider_and_model(
    config: AiConfig,
) -> tuple[str | None, str | None]:
    provider = (config.ai_provider or "").strip().lower() or None
    if provider == "deepseek":
        return provider, config.deepseek_model
    if provider == "claude":
        return provider, config.anthropic_model
    return provider, None


def _notes_from_payload(payload: Any) -> list[str]:
    if isinstance(payload, dict) and isinstance(payload.get("notes"), list):
        return [
            str(note)[:180]
            for note in payload["notes"]
            if str(note).strip()
        ][:8]
    return []


def modele_3d_from_response(
    element: Any,
    content: str | dict[str, Any] | list[Any],
    *,
    config: AiConfig | None = None,
) -> dict[str, Any]:
    """Construit la représentation 3D depuis la réponse brute d'un modèle.

    Utilisé en mode « copier / coller » : la réponse collée par l'utilisateur
    est convertie en maquette puis en OBJ. Contrairement à
    :func:`generate_modele_3d`, aucune maquette de repli n'est produite : une
    réponse illisible lève :class:`Modele3DError`.
    """
    config = config or get_ai_config()
    try:
        payload = content if isinstance(content, (dict, list)) else extract_json(content)
        parts = normalize_blueprint(payload)
    except Modele3DError:
        raise
    except Exception as exc:  # noqa: BLE001 - réponse brute inexploitable
        raise Modele3DError(f"réponse IA 3D illisible: {exc}") from exc
    notes = _notes_from_payload(payload)
    obj, palette = build_obj(
        parts, code_element=getattr(element, "code_element", "") or ""
    )
    provider, model = _provider_and_model(config)
    return {
        "obj": obj,
        "palette": palette,
        "provider": provider,
        "model": model,
        "notes": notes,
        "parts": parts,
    }


def generate_modele_3d(
    element: Any,
    *,
    config: AiConfig | None = None,
) -> dict[str, Any]:
    """Génère la représentation 3D d'un élément.

    Renvoie un dictionnaire ``{"obj", "palette", "provider", "model", "notes"}``.
    En cas d'indisponibilité de l'IA, une maquette déterministe est utilisée.
    """
    config = config or get_ai_config()

    try:
        content = call_model(build_prompt(element), config)
        return modele_3d_from_response(element, content, config=config)
    except Modele3DError as exc:
        logger.warning("Génération 3D par IA impossible (%s), repli déterministe", exc)
        notes = [f"IA indisponible ({exc}) : maquette déterministe utilisée."]
        parts = fallback_blueprint(element)
    except Exception as exc:  # noqa: BLE001 - réponse inexploitable
        logger.warning("Réponse IA 3D inexploitable (%s), repli déterministe", exc)
        notes = ["Réponse IA inexploitable : maquette déterministe utilisée."]
        parts = fallback_blueprint(element)

    obj, palette = build_obj(parts, code_element=getattr(element, "code_element", "") or "")
    return {
        "obj": obj,
        "palette": palette,
        "provider": None,
        "model": None,
        "notes": notes,
        "parts": parts,
    }
