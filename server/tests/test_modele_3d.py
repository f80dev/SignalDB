from __future__ import annotations

import json

import pytest

from app.services import modele_3d
from app.services.modele_3d import (
    Modele3DError,
    build_obj,
    build_prompt,
    fallback_blueprint,
    generate_modele_3d,
    modele_3d_from_response,
    normalize_blueprint,
)


class _Element:
    code_element = "PLAQUE-01"
    titre = "Plaque de porte"
    categorie = "Signalétique de sécurité"
    code_support = "P"
    support_materiau = "Aluminium"
    decoration_standard = "Fond bleu"
    typographie_standard = "Arial"
    fixation_standard = "Vis M6"
    environnement = "INTERIEUR"
    mode_pose = "MURAL"
    nombre_faces = 1
    dimensions_mm = {"largeur_mm": 300, "hauteur_mm": 150, "profondeur_mm": 10}
    hauteur_pose_pmr_mm = 1450
    est_modulable = False


def test_normalize_blueprint_clamps_values():
    parts = normalize_blueprint(
        {
            "parts": [
                {
                    "nom": "panneau",
                    "largeur_mm": 300,
                    "hauteur_mm": 150,
                    "profondeur_mm": 10,
                    "x_mm": 0,
                    "y_mm": 1500,
                    "z_mm": 0,
                    "couleur": "F5F5F5",
                }
            ]
        }
    )
    assert len(parts) == 1
    part = parts[0]
    assert part["nom"] == "panneau"
    assert part["couleur"] == "#f5f5f5"
    assert part["hauteur_mm"] == 150


def test_normalize_blueprint_rejects_empty():
    with pytest.raises(Modele3DError):
        normalize_blueprint({"parts": []})


def test_build_obj_produces_vertices_and_faces():
    parts = normalize_blueprint(
        {
            "parts": [
                {
                    "nom": "panneau",
                    "largeur_mm": 1000,
                    "hauteur_mm": 500,
                    "profondeur_mm": 100,
                    "y_mm": 250,
                }
            ]
        }
    )
    obj, palette = build_obj(parts, code_element="PLAQUE-01")
    assert "# element: PLAQUE-01" in obj
    assert obj.count("\nv ") == 8
    assert "\nf " in obj
    assert palette == {"panneau": "#d9d9d9"}


def test_fallback_blueprint_uses_element_dimensions():
    parts = fallback_blueprint(_Element())
    assert parts
    assert parts[0]["largeur_mm"] == 300
    assert parts[0]["profondeur_mm"] == 10


def test_fallback_blueprint_depends_on_pose_mode():
    class _Totem(_Element):
        mode_pose = "SOL"
        dimensions_mm = {"largeur_mm": 600, "hauteur_mm": 2000, "profondeur_mm": 120}

    names = [part["nom"] for part in fallback_blueprint(_Totem())]
    assert "totem" in names
    assert "platine_ancrage" in names


def test_fallback_blueprint_builds_flag_for_drapeau():
    class _Drapeau(_Element):
        mode_pose = "DRAPEAU"
        dimensions_mm = {"largeur_mm": 1500, "hauteur_mm": 900, "profondeur_mm": 30}

    names = [part["nom"] for part in fallback_blueprint(_Drapeau())]
    assert names == ["mat", "tissu"]


def test_fallback_blueprint_builds_hanging_band():
    class _Suspendu(_Element):
        mode_pose = "SUSPENDU"
        hauteur_pose_pmr_mm = 2500
        dimensions_mm = {"largeur_mm": 1200, "hauteur_mm": 300, "profondeur_mm": 60}

    names = [part["nom"] for part in fallback_blueprint(_Suspendu())]
    assert names[0] == "bandeau"
    assert "tige_1" in names
    assert "tige_2" in names


def test_build_prompt_contains_element_characteristics():
    prompt = build_prompt(_Element())
    assert "PLAQUE-01" in prompt
    assert "MURAL" in prompt


def test_generate_modele_3d_uses_ai_answer(monkeypatch):
    answer = json.dumps(
        {
            "parts": [
                {
                    "nom": "panneau",
                    "largeur_mm": 300,
                    "hauteur_mm": 150,
                    "profondeur_mm": 10,
                    "x_mm": 0,
                    "y_mm": 1500,
                    "z_mm": 0,
                    "couleur": "#ffffff",
                }
            ],
            "notes": ["panneau simple"],
        }
    )
    monkeypatch.setattr(modele_3d, "call_model", lambda prompt, config=None: answer)

    from app.services.ai_settings import AiConfig

    config = AiConfig(
        ai_provider="deepseek",
        deepseek_api_key="key",
        deepseek_model="deepseek-chat",
    )
    result = generate_modele_3d(_Element(), config=config)

    assert result["provider"] == "deepseek"
    assert result["model"] == "deepseek-chat"
    assert "\nv " in result["obj"]
    assert result["palette"]["panneau"] == "#ffffff"


def test_generate_modele_3d_falls_back_when_ai_fails(monkeypatch):
    def _boom(prompt, config=None):
        raise Modele3DError("indisponible")

    monkeypatch.setattr(modele_3d, "call_model", _boom)

    from app.services.ai_settings import AiConfig

    config = AiConfig(ai_provider="manual")
    result = generate_modele_3d(_Element(), config=config)

    assert result["provider"] is None
    assert "\nv " in result["obj"]
    assert result["notes"]


def test_modele_3d_from_response_manual():
    from app.services.ai_settings import AiConfig

    content = json.dumps(
        {
            "parts": [
                {
                    "nom": "panneau",
                    "largeur_mm": 300,
                    "hauteur_mm": 150,
                    "profondeur_mm": 10,
                    "y_mm": 1450,
                    "couleur": "#123456",
                }
            ],
            "notes": ["collé à la main"],
        }
    )
    result = modele_3d_from_response(
        _Element(), content, config=AiConfig(ai_provider="manual")
    )

    assert result["provider"] == "manual"
    assert result["model"] is None
    assert result["notes"] == ["collé à la main"]
    assert result["palette"]["panneau"] == "#123456"
    assert "\nv " in result["obj"]


def test_modele_3d_from_response_rejects_invalid_answer():
    from app.services.ai_settings import AiConfig

    with pytest.raises(Modele3DError):
        modele_3d_from_response(
            _Element(), "pas du JSON", config=AiConfig(ai_provider="manual")
        )
