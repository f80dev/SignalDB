"""Analyse d'une photo d'élément de signalétique par un modèle de vision.

Le service transforme une image (photo de panneau, extrait de plan, capture de
catalogue fournisseur) en champs prêts à créer un élément : code, titre,
catégorie, dimensions, matériau, mode de pose, etc.

Trois familles de fournisseurs sont supportées, sélectionnées par
`VISION_PROVIDER` :

- ``claude`` : API Anthropic (bloc image base64) ;
- ``openai`` : toute API compatible OpenAI (xAI, DashScope/Qwen-VL, vLLM,
  Ollama en mode OpenAI…) via `VISION_BASE_URL` ;
- ``gemini`` : API Google Generative Language (inline_data base64).

Sans fournisseur configuré, ``analyze_image`` lève ``VisionNotConfigured`` :
l'API répond alors 503 avec un message explicite plutôt que d'échouer
silencieusement.
"""

from __future__ import annotations

import base64
import json
import logging
import re
from typing import Any

from app.config import Settings, settings as default_settings
from app.schemas.elements import (
    ENVIRONNEMENTS,
    MODES_POSE,
    ElementImageAnalysis,
)

logger = logging.getLogger(__name__)

SUPPORTED_MEDIA_TYPES = {
    "image/png": "image/png",
    "image/jpeg": "image/jpeg",
    "image/jpg": "image/jpeg",
    "image/webp": "image/webp",
    "image/gif": "image/gif",
}

TEXT_FIELDS = (
    "code_element",
    "titre",
    "categorie",
    "code_support",
    "support_materiau",
    "decoration_standard",
    "typographie_standard",
    "fixation_standard",
)

SYSTEM_PROMPT = (
    "Tu es un ingénieur en signalétique. On te fournit la photo d'un panneau, "
    "d'une plaque, d'un totem ou d'un extrait de plan de signalétique. "
    "Extrais les paramètres techniques nécessaires à la création de l'élément "
    "correspondant dans un catalogue.\n"
    "Réponds UNIQUEMENT par un objet JSON valide, sans texte autour, de la forme :\n"
    '{"code_element": null, "titre": null, "categorie": null, "code_support": null, '
    '"support_materiau": null, "decoration_standard": null, '
    '"typographie_standard": null, "fixation_standard": null, '
    '"description_support": null, "couleurs_ref": [], "images_ref": [], '
    '"environnement": null, "mode_pose": null, "nombre_faces": null, '
    '"hauteur_pose_pmr_mm": null, "dimensions_mm": null, "est_modulable": null, '
    '"champs_deduits": [], "notes": [], "confiance": 0.0}\n'
    "Règles :\n"
    "- N'invente jamais une valeur : si l'information n'est pas visible ou "
    "raisonnablement déductible, mets null.\n"
    f"- environnement ∈ {list(ENVIRONNEMENTS)} ; mode_pose ∈ {list(MODES_POSE)}.\n"
    "- dimensions_mm : objet en millimètres, par exemple "
    '{"largeur_mm": 300, "hauteur_mm": 100} si des cotes lisibles figurent sur '
    "l'image, sinon null.\n"
    "- hauteur_pose_pmr_mm : entier en millimètres (accessibilité PMR), sinon null.\n"
    "- nombre_faces : entier (1 pour un panneau simple face).\n"
    "- est_modulable : true seulement si l'élément est visiblement composé de "
    "modules assemblés.\n"
    "- description_support : phrase décrivant le support (matériau, finition, "
    "portée de l'image), null si l'image ne le permet pas.\n"
    "- couleurs_ref : liste des couleurs dominantes identifiées, par exemple "
    '[{"nom": "Bleu signal", "hex": "#0055A4", "reference": null}]. '
    "Laisse vide si aucune couleur n'est identifiable.\n"
    "- images_ref : liste des images, logos ou pictogrammes visibles, par exemple "
    '[{"nom": "Logo hôpital", "chemin": null, "format": null, "variante": null}]. '
    "Laisse vide si l'élément ne comporte aucun visuel identifiable.\n"
    "- champs_deduits : liste des noms de champs que tu as déduits par "
    "raisonnement plutôt que lus directement sur l'image.\n"
    "- notes : courtes remarques utiles à l'opérateur (texte illisible, "
    "matériau incertain, cotes absentes…).\n"
    "- confiance : nombre entre 0 et 1 estimant la fiabilité globale de "
    "l'extraction."
)

USER_PROMPT = "Analyse cette image de signalétique et renvoie le JSON demandé."


class VisionError(RuntimeError):
    """Échec de l'analyse d'image (appel modèle ou réponse inexploitable)."""


class VisionNotConfigured(VisionError):
    """Aucun fournisseur de vision n'est configuré."""


# ---------------------------------------------------------------------------
# Normalisation de la réponse du modèle (pure, testable hors ligne)
# ---------------------------------------------------------------------------


def normalize_media_type(raw: str | None) -> str:
    """Ramène le type MIME fourni par le navigateur à un type accepté."""
    media = (raw or "").split(";", 1)[0].strip().lower()
    if media not in SUPPORTED_MEDIA_TYPES:
        raise VisionError(
            "format d'image non supporté "
            f"({raw or 'inconnu'}) : utilisez PNG, JPEG, WebP ou GIF"
        )
    return SUPPORTED_MEDIA_TYPES[media]


def extract_json(content: str) -> Any:
    """Isole l'objet JSON d'une réponse éventuellement entourée de markdown."""
    text = (content or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            raise VisionError("réponse du modèle sans JSON exploitable") from None
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError as exc:
            raise VisionError(f"JSON invalide dans la réponse du modèle: {exc}") from exc


def _clean_text(value: Any, max_length: int) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in ("null", "none", "n/a", "inconnu"):
        return None
    return text[:max_length]


def _clean_int(value: Any, *, minimum: int, maximum: int) -> int | None:
    if value is None or value == "":
        return None
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return None
    return max(minimum, min(maximum, number))


def _clean_dimensions(value: Any) -> dict | list | None:
    if not isinstance(value, (dict, list)) or not value:
        return None
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for key, raw in value.items():
            name = str(key).strip()[:60]
            if not name:
                continue
            number = _clean_int(raw, minimum=0, maximum=100000)
            cleaned[name] = number if number is not None else str(raw)[:60]
        return cleaned or None
    cleaned_list = [
        item for item in (_clean_int(entry, minimum=0, maximum=100000) for entry in value)
        if item is not None
    ]
    return cleaned_list or None


def _clean_str_list(value: Any, limit: int = 8) -> list[str]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for entry in value:
        text = str(entry).strip()
        if text and text not in result:
            result.append(text[:180])
        if len(result) >= limit:
            break
    return result


def _clean_couleurs_ref(value: Any, limit: int = 20) -> list[dict[str, str | None]]:
    """Normalise l'ensemble de couleurs renvoyé par le modèle.

    Accepte une liste d'objets ``{"nom", "hex", "reference"}`` ou une liste de
    chaînes (nom de couleur, code RAL/Pantone ou valeur hexadécimale).
    """
    if not isinstance(value, list):
        return []
    result: list[dict[str, str | None]] = []
    for entry in value:
        item: dict[str, str | None]
        if isinstance(entry, dict):
            item = {
                "nom": _clean_text(entry.get("nom"), 120),
                "hex": _clean_text(entry.get("hex"), 20),
                "reference": _clean_text(entry.get("reference"), 120),
            }
        else:
            text = _clean_text(entry, 120)
            if not text:
                continue
            item = {"nom": None, "hex": None, "reference": text}
            if text.startswith("#"):
                item["hex"] = text
                item["reference"] = None
                item["nom"] = None
        if not any(item.values()):
            continue
        result.append(item)
        if len(result) >= limit:
            break
    return result


def _clean_images_ref(value: Any, limit: int = 20) -> list[dict[str, str | None]]:
    """Normalise l'ensemble d'images renvoyé par le modèle.

    Accepte une liste d'objets ``{"nom", "chemin", "format", "variante"}`` ou
    une liste de chaînes (chemin de fichier ou nom de visuel).
    """
    if not isinstance(value, list):
        return []
    result: list[dict[str, str | None]] = []
    for entry in value:
        item: dict[str, str | None]
        if isinstance(entry, dict):
            item = {
                "nom": _clean_text(entry.get("nom"), 120),
                "chemin": _clean_text(entry.get("chemin"), 500),
                "format": _clean_text(entry.get("format"), 20),
                "variante": _clean_text(entry.get("variante"), 60),
            }
        else:
            text = _clean_text(entry, 500)
            if not text:
                continue
            item = {"nom": None, "chemin": text, "format": None, "variante": None}
        if not any(item.values()):
            continue
        result.append(item)
        if len(result) >= limit:
            break
    return result


def normalize_analysis(payload: Any) -> dict[str, Any]:
    """Normalise le JSON du modèle en champs sûrs pour l'API.

    Les valeurs inconnues deviennent ``None``, les énumérations sont validées,
    les nombres bornés. Les clés ``code_element`` et ``titre`` restent
    facultatives : c'est l'utilisateur qui complète avant l'enregistrement.
    """
    if isinstance(payload, dict) and isinstance(payload.get("element"), dict):
        payload = payload["element"]
    if not isinstance(payload, dict):
        raise VisionError("réponse du modèle inattendue (objet JSON attendu)")

    data: dict[str, Any] = {}
    limits = {
        "code_element": 60,
        "titre": 255,
        "categorie": 120,
        "code_support": 30,
        "support_materiau": 120,
        "decoration_standard": 500,
        "typographie_standard": 120,
        "fixation_standard": 120,
    }
    for field in TEXT_FIELDS:
        data[field] = _clean_text(payload.get(field), limits[field])

    env = _clean_text(payload.get("environnement"), 20)
    if env and env.upper() in ENVIRONNEMENTS:
        data["environnement"] = env.upper()
    else:
        data["environnement"] = None

    mode = _clean_text(payload.get("mode_pose"), 20)
    if mode and mode.upper() in MODES_POSE:
        data["mode_pose"] = mode.upper()
    else:
        data["mode_pose"] = None

    data["nombre_faces"] = _clean_int(payload.get("nombre_faces"), minimum=1, maximum=20)
    data["hauteur_pose_pmr_mm"] = _clean_int(
        payload.get("hauteur_pose_pmr_mm"), minimum=0, maximum=3000
    )
    data["dimensions_mm"] = _clean_dimensions(payload.get("dimensions_mm"))

    modulable = payload.get("est_modulable")
    if isinstance(modulable, str):
        modulable = modulable.strip().lower() in ("true", "1", "oui", "yes", "vrai")
    data["est_modulable"] = None if modulable is None else bool(modulable)

    data["description_support"] = _clean_text(payload.get("description_support"), 2000)
    data["couleurs_ref"] = _clean_couleurs_ref(payload.get("couleurs_ref"))
    data["images_ref"] = _clean_images_ref(payload.get("images_ref"))

    data["champs_deduits"] = [
        name for name in _clean_str_list(payload.get("champs_deduits"), limit=12)
        if name in TEXT_FIELDS
        or name
        in (
            "environnement",
            "mode_pose",
            "nombre_faces",
            "hauteur_pose_pmr_mm",
            "dimensions_mm",
            "est_modulable",
            "description_support",
            "couleurs_ref",
            "images_ref",
        )
    ]
    data["notes"] = _clean_str_list(payload.get("notes"), limit=8)

    confidence = payload.get("confiance")
    if confidence is None:
        data["confiance"] = None
    else:
        try:
            data["confiance"] = max(0.0, min(1.0, float(confidence)))
        except (TypeError, ValueError):
            data["confiance"] = None
    return data


# ---------------------------------------------------------------------------
# Appels aux fournisseurs de vision
# ---------------------------------------------------------------------------


def _vision_settings(config: Settings | None) -> Settings:
    return config or default_settings


def _require(value: str, name: str) -> str:
    if not (value or "").strip():
        raise VisionNotConfigured(
            f"analyse d'image non configurée : renseignez {name} dans server/.env"
        )
    return value.strip()


def _call_claude(config: Settings, image: bytes, media_type: str) -> str:
    api_key = _require(config.vision_api_key or config.anthropic_api_key, "VISION_API_KEY")
    model = (config.vision_model or config.anthropic_model or "").strip()
    import anthropic

    client = anthropic.Anthropic(api_key=api_key)
    try:
        response = client.messages.create(
            model=model,
            max_tokens=1600,
            system=SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media_type,
                                "data": base64.b64encode(image).decode("ascii"),
                            },
                        },
                        {"type": "text", "text": USER_PROMPT},
                    ],
                }
            ],
        )
    except Exception as exc:  # noqa: BLE001 - erreur traduite en erreur HTTP
        raise VisionError(f"appel Claude échoué: {exc}") from exc
    parts = [
        getattr(block, "text", "")
        for block in response.content
        if getattr(block, "type", "") == "text"
    ]
    return "".join(parts)


def _call_openai_compatible(config: Settings, image: bytes, media_type: str) -> str:
    import httpx

    api_key = _require(config.vision_api_key, "VISION_API_KEY")
    model = _require(config.vision_model, "VISION_MODEL")
    base_url = _require(config.vision_base_url, "VISION_BASE_URL").rstrip("/")
    data_url = f"data:{media_type};base64,{base64.b64encode(image).decode('ascii')}"
    payload = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": data_url}},
                    {"type": "text", "text": USER_PROMPT},
                ],
            },
        ],
    }
    try:
        response = httpx.post(
            f"{base_url}/chat/completions",
            json=payload,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=120,
        )
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPError as exc:
        raise VisionError(f"appel du modèle de vision échoué: {exc}") from exc
    try:
        return data["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError) as exc:
        raise VisionError("réponse inattendue du modèle de vision") from exc


def _call_gemini(config: Settings, image: bytes, media_type: str) -> str:
    import httpx

    api_key = _require(config.vision_api_key, "VISION_API_KEY")
    model = _require(config.vision_model, "VISION_MODEL")
    base_url = (config.vision_base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "inline_data": {
                            "mime_type": media_type,
                            "data": base64.b64encode(image).decode("ascii"),
                        }
                    },
                    {"text": USER_PROMPT},
                ],
            }
        ],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
    }
    try:
        response = httpx.post(
            f"{base_url}/models/{model}:generateContent",
            params={"key": api_key},
            json=payload,
            timeout=120,
        )
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPError as exc:
        raise VisionError(f"appel Gemini échoué: {exc}") from exc
    try:
        parts = data["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError) as exc:
        raise VisionError("réponse inattendue de Gemini") from exc
    return "".join(str(part.get("text", "")) for part in parts if isinstance(part, dict))


PROVIDERS = {
    "claude": _call_claude,
    "openai": _call_openai_compatible,
    "gemini": _call_gemini,
}

# Alias acceptés dans VISION_PROVIDER → nom canonique.
PROVIDER_ALIASES = {
    "claude": "claude",
    "anthropic": "claude",
    "openai": "openai",
    "gemini": "gemini",
    "google": "gemini",
}


def resolve_provider(config: Settings | None = None) -> str:
    """Nom canonique du fournisseur de vision (chaîne vide si aucun)."""
    config = _vision_settings(config)
    provider = (config.vision_provider or "").strip().lower()
    if not provider and (config.vision_api_key or "").strip():
        provider = "openai"
    return PROVIDER_ALIASES.get(provider, "")


def analyze_image(
    image: bytes,
    media_type: str,
    *,
    config: Settings | None = None,
) -> ElementImageAnalysis:
    """Analyse une image et renvoie les paramètres extraits de l'élément."""
    config = _vision_settings(config)
    if not image:
        raise VisionError("image vide")

    max_bytes = max(1, config.max_image_mb) * 1024 * 1024
    if len(image) > max_bytes:
        raise VisionError(f"image trop volumineuse (max {config.max_image_mb} MB)")

    media = normalize_media_type(media_type)
    provider = resolve_provider(config)
    if not provider:
        raise VisionNotConfigured(
            "analyse d'image non configurée : renseignez VISION_PROVIDER "
            "(claude, openai ou gemini) et VISION_API_KEY dans server/.env"
        )

    logger.info("Analyse d'image via %s (%d octets, %s)", provider, len(image), media)
    content = PROVIDERS[provider](config, image, media)
    data = normalize_analysis(extract_json(content))
    return ElementImageAnalysis(
        **data,
        provider=provider,
        model=(config.vision_model or None),
    )
