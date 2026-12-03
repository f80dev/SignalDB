from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.schemas.projets import NuancierCharte, ProjetCreate, ProjetUpdate
from app.services.charte import empty_nuancier, merge_nuancier


def test_empty_nuancier_has_the_expected_structure():
    nuancier = empty_nuancier()
    assert nuancier == {
        "version": 1,
        "polices": [],
        "couleurs": [],
        "pictogrammes": [],
    }


def test_merge_nuancier_preserves_unknown_keys():
    existing = {"KANDINSKY": "Pantone 7409 C", "couleurs": [{"nom": "Ancienne"}]}
    merged = merge_nuancier(existing, empty_nuancier())
    assert merged["KANDINSKY"] == "Pantone 7409 C"
    assert merged["couleurs"] == []


def test_merge_nuancier_overwrites_known_keys():
    merged = merge_nuancier(
        {"version": 1, "couleurs": [{"nom": "Ancienne"}]},
        {"version": 1, "couleurs": [], "pictogrammes": []},
    )
    assert merged["couleurs"] == []
    assert merged["pictogrammes"] == []


def test_merge_nuancier_handles_missing_values():
    assert merge_nuancier(None, empty_nuancier()) == empty_nuancier()
    assert merge_nuancier(None, None) == {}


def test_nuancier_accepts_a_complete_charte():
    nuancier = NuancierCharte(
        polices=[
            {
                "nom": "Omnes Semi-Bold",
                "usages": ["Titres"],
                "fichiers": [
                    {
                        "chemin": "C:/polices/Omnes-SemiBold.otf",
                        "format": "otf",
                        "poids": "SemiBold",
                        "style": None,
                    }
                ],
            }
        ],
        couleurs=[
            {
                "nom": "Bleu Hôpital",
                "hex": "#1B5EA8",
                "usages": ["Titres"],
                "reference": "Pantone 7409 C",
                "ordre": 0,
            }
        ],
        pictogrammes=[
            {
                "nom": "Sortie de secours",
                "description": "Pictogramme ISO 7001.",
                "representations": [
                    {
                        "chemin": "https://cdn/evacuation.svg",
                        "format": "svg",
                        "variante": "monochrome",
                    }
                ],
            }
        ],
    )
    assert nuancier.version == 1
    assert nuancier.couleurs[0].hex == "#1B5EA8"
    assert nuancier.pictogrammes[0].representations[0].variante == "monochrome"


def test_nuancier_rejects_an_invalid_hex():
    with pytest.raises(ValidationError):
        NuancierCharte(couleurs=[{"nom": "Bleu", "hex": "1B5EA8"}])


def test_nuancier_rejects_an_empty_name():
    with pytest.raises(ValidationError):
        NuancierCharte(polices=[{"nom": "", "usages": [], "fichiers": []}])


def test_nuancier_rejects_an_empty_path():
    with pytest.raises(ValidationError):
        NuancierCharte(
            pictogrammes=[
                {
                    "nom": "Sortie",
                    "description": None,
                    "representations": [{"chemin": "", "format": "svg", "variante": None}],
                }
            ]
        )


def test_projet_create_accepts_a_nuancier():
    payload = ProjetCreate(
        reference_affaire="788393",
        nom="Hôpital",
        nuancier_charte=empty_nuancier(),
    )
    dumped = payload.model_dump(mode="json")
    assert dumped["nuancier_charte"] == empty_nuancier()


def test_projet_update_keeps_the_nuancier_optional():
    payload = ProjetUpdate(nom="Hôpital")
    assert "nuancier_charte" not in payload.model_dump(exclude_unset=True)
