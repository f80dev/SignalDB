from __future__ import annotations

import pytest

from app.services.element_vision import (
    VisionError,
    VisionNotConfigured,
    analyze_image,
    extract_json,
    normalize_analysis,
    normalize_media_type,
    resolve_provider,
)


def _settings(**overrides):
    from app.config import Settings

    base = {
        "database_url": "postgresql+psycopg://user@localhost:5432/db",
        "vision_provider": "",
        "vision_api_key": "",
        "vision_model": "",
        "vision_base_url": "",
    }
    base.update(overrides)
    return Settings(**base)


def test_normalize_extracts_catalog_fields():
    payload = {
        "code_element": "  BAT-042 ",
        "titre": "SORTIE DE SECOURS",
        "categorie": "Signalétique de sécurité",
        "environnement": "exterieur",
        "mode_pose": "mural",
        "nombre_faces": "2",
        "hauteur_pose_pmr_mm": "1450",
        "dimensions_mm": {"largeur_mm": "300", "hauteur_mm": 100},
        "est_modulable": "non",
        "champs_deduits": ["environnement", "inconnu_xyz"],
        "notes": ["Cotes absentes de l'image"],
        "confiance": 0.82,
    }

    result = normalize_analysis(payload)

    assert result["code_element"] == "BAT-042"
    assert result["titre"] == "SORTIE DE SECOURS"
    assert result["environnement"] == "EXTERIEUR"
    assert result["mode_pose"] == "MURAL"
    assert result["nombre_faces"] == 2
    assert result["hauteur_pose_pmr_mm"] == 1450
    assert result["dimensions_mm"] == {"largeur_mm": 300, "hauteur_mm": 100}
    assert result["est_modulable"] is False
    assert result["champs_deduits"] == ["environnement"]
    assert result["notes"] == ["Cotes absentes de l'image"]
    assert result["confiance"] == pytest.approx(0.82)


def test_normalize_rejects_unknown_enums_and_empty_values():
    payload = {
        "environnement": "PARTOUT",
        "mode_pose": "AIMANTE",
        "code_element": "   ",
        "titre": "null",
        "nombre_faces": 0,
        "hauteur_pose_pmr_mm": 9000,
        "dimensions_mm": "300x100",
        "confiance": "beaucoup",
    }

    result = normalize_analysis(payload)

    assert result["environnement"] is None
    assert result["mode_pose"] is None
    assert result["code_element"] is None
    assert result["titre"] is None
    assert result["nombre_faces"] == 1  # borné au minimum
    assert result["hauteur_pose_pmr_mm"] == 3000  # borné au maximum
    assert result["dimensions_mm"] is None
    assert result["confiance"] is None


def test_normalize_accepts_nested_element_key():
    result = normalize_analysis({"element": {"titre": "TOTEM ACCUEIL"}})
    assert result["titre"] == "TOTEM ACCUEIL"


def test_normalize_extracts_charter_references():
    payload = {
        "description_support": "  Panneau aluminium anodisé, sérigraphie 2 faces  ",
        "couleurs_ref": [
            {"nom": "Bleu signal", "hex": "#0055A4", "reference": "RAL 5015"},
            {"nom": "Blanc", "hex": None, "reference": None},
            {"": "", "hex": None, "reference": None},
        ],
        "images_ref": [
            {"nom": "Logo", "chemin": "logos/hopital.svg", "format": "svg"},
            "sortie.svg",
        ],
        "champs_deduits": ["couleurs_ref", "images_ref", "inconnu"],
    }

    result = normalize_analysis(payload)

    assert result["description_support"] == "Panneau aluminium anodisé, sérigraphie 2 faces"
    assert result["couleurs_ref"] == [
        {"nom": "Bleu signal", "hex": "#0055A4", "reference": "RAL 5015"},
        {"nom": "Blanc", "hex": None, "reference": None},
    ]
    assert result["images_ref"] == [
        {
            "nom": "Logo",
            "chemin": "logos/hopital.svg",
            "format": "svg",
            "variante": None,
        },
        {"nom": None, "chemin": "sortie.svg", "format": None, "variante": None},
    ]
    assert result["champs_deduits"] == ["couleurs_ref", "images_ref"]


def test_normalize_accepts_plain_colour_and_image_strings():
    result = normalize_analysis(
        {"couleurs_ref": ["#FFFFFF", "RAL 7016"], "images_ref": "logo.png"}
    )

    assert result["couleurs_ref"] == [
        {"nom": None, "hex": "#FFFFFF", "reference": None},
        {"nom": None, "hex": None, "reference": "RAL 7016"},
    ]
    # une valeur unique n'est pas une liste : l'ensemble reste vide
    assert result["images_ref"] == []


def test_normalize_ignores_malformed_charter_references():
    result = normalize_analysis(
        {
            "description_support": None,
            "couleurs_ref": "pas une liste",
            "images_ref": {"nom": "objet"},
        }
    )

    assert result["description_support"] is None
    assert result["couleurs_ref"] == []
    assert result["images_ref"] == []


def test_normalize_rejects_non_object_payload():
    with pytest.raises(VisionError):
        normalize_analysis(["pas", "un", "objet"])


def test_extract_json_handles_markdown_fence_and_noise():
    assert extract_json('```json\n{"titre": "A"}\n```') == {"titre": "A"}
    assert extract_json('Voici le résultat : {"titre": "B"} — voilà.') == {"titre": "B"}
    with pytest.raises(VisionError):
        extract_json("aucun json ici")


def test_media_type_whitelist():
    assert normalize_media_type("image/png") == "image/png"
    assert normalize_media_type("image/jpg; charset=binary") == "image/jpeg"
    with pytest.raises(VisionError):
        normalize_media_type("application/pdf")


def test_resolve_provider_variants():
    assert resolve_provider(_settings()) == ""
    assert resolve_provider(_settings(vision_provider="claude")) == "claude"
    assert resolve_provider(_settings(vision_provider="Anthropic")) == "claude"
    assert resolve_provider(_settings(vision_provider="gemini")) == "gemini"
    # une clé seule suffit à activer le mode compatible OpenAI
    assert resolve_provider(_settings(vision_api_key="sk-test")) == "openai"
    # fournisseur inconnu → non configuré
    assert resolve_provider(_settings(vision_provider="magique")) == ""


def test_analyze_image_without_provider_raises_not_configured():
    with pytest.raises(VisionNotConfigured):
        analyze_image(b"\x89PNG\r\n\x1a\n", "image/png", config=_settings())


def test_analyze_image_rejects_empty_and_oversized(monkeypatch):
    with pytest.raises(VisionError):
        analyze_image(b"", "image/png", config=_settings())

    monkeypatch.setattr("app.services.element_vision.PROVIDERS", {"openai": lambda *a, **k: "{}"})
    with pytest.raises(VisionError, match="volumineuse"):
        analyze_image(
            b"x" * (2 * 1024 * 1024),
            "image/png",
            config=_settings(vision_api_key="sk-test", max_image_mb=1),
        )


def test_analyze_image_uses_provider_and_tags_result(monkeypatch):
    captured: dict[str, str] = {}

    def fake_provider(config, image, media_type):
        captured["media"] = media_type
        captured["bytes"] = str(len(image))
        return (
            '{"titre": "PLAQUE DE PORTE", "environnement": "interieur", '
            '"nombre_faces": 1, "notes": ["Texte partiellement lisible"]}'
        )

    monkeypatch.setattr(
        "app.services.element_vision.PROVIDERS", {"openai": fake_provider}
    )
    result = analyze_image(
        b"\x89PNG-fake",
        "image/png",
        config=_settings(
            vision_provider="openai", vision_api_key="sk-test", vision_model="qwen-vl"
        ),
    )

    assert captured == {"media": "image/png", "bytes": "9"}
    assert result.titre == "PLAQUE DE PORTE"
    assert result.environnement == "INTERIEUR"
    assert result.nombre_faces == 1
    assert result.provider == "openai"
    assert result.model == "qwen-vl"
    assert result.notes == ["Texte partiellement lisible"]
