from __future__ import annotations

from types import SimpleNamespace

from app.services.ai_service import normalize_response


def _items(count: int):
    return [{"code_element": f"BAT-{i:03d}"} for i in range(count)]


def test_normalize_valid_response():
    payload = {
        "items": [
            {
                "environnement": "exterieur",
                "mode_pose": "vitrophanie",
                "hauteur_pose_pmr_mm": "1600",
                "est_modulable": "oui",
            }
        ]
    }
    result = normalize_response(payload, 1)
    assert result == [
        {
            "environnement": "EXTERIEUR",
            "mode_pose": "VITROPHANIE",
            "hauteur_pose_pmr_mm": 1600,
            "est_modulable": True,
        }
    ]


def test_normalize_rejects_bad_enum_and_count():
    assert normalize_response({"items": [{"environnement": "PARTOUT", "mode_pose": "MURAL"}]}, 1) is None
    assert normalize_response({"items": []}, 2) is None


def test_normalize_clamps_height():
    payload = {
        "items": [
            {
                "environnement": "INTERIEUR",
                "mode_pose": "MURAL",
                "hauteur_pose_pmr_mm": 9000,
                "est_modulable": False,
            }
        ]
    }
    result = normalize_response(payload, 1)
    assert result[0]["hauteur_pose_pmr_mm"] == 3000
