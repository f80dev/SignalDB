from __future__ import annotations

import pytest

from app.models import ElementSignaletique
from app.schemas.elements import BatchVariation, ElementDuplicateRequest
from app.services.duplication import build_duplicates, get_path


def make_source() -> ElementSignaletique:
    source = ElementSignaletique(
        code_element="BAT-050",
        categorie="Identifications chambres",
        titre="PORTE CHAMBRE",
        code_support="Ch",
        support_materiau="Plexiglas",
        decoration_standard="Texte : Chambre",
        dimensions_mm={"hauteur_chiffres_mm": 65},
        environnement="INTERIEUR",
        mode_pose="MURAL",
        est_modulable=True,
    )
    source.id = 7
    return source


def test_simple_duplicate_with_dotted_variations():
    source = make_source()
    payload = ElementDuplicateRequest(
        new_code_element="BAT-050-CH101",
        variations={
            "titre": "PORTE CHAMBRE 101",
            "decoration_standard": "Texte : Chambre 101",
            "dimensions_mm.hauteur_chiffres_mm": 80,
        },
    )
    variants = build_duplicates(source, payload)
    assert len(variants) == 1
    variant = variants[0]
    assert variant["code_element"] == "BAT-050-CH101"
    assert variant["parent_element_id"] == 7
    assert variant["titre"] == "PORTE CHAMBRE 101"
    assert variant["dimensions_mm"] == {"hauteur_chiffres_mm": 80}
    assert variant["code_support"] == "Ch"


def test_batch_duplicate_codes_and_variations():
    source = make_source()
    payload = ElementDuplicateRequest(
        variations={"categorie": "Chambres"},
        batch_variations=[
            BatchVariation(suffixe_code="101", champ="titre", valeur="Chambre 101"),
            BatchVariation(suffixe_code="102", champ="titre", valeur="Chambre 102"),
            BatchVariation(
                suffixe_code="103",
                champ="specs_electriques.tension",
                valeur="230V",
            ),
        ]
    )
    variants = build_duplicates(source, payload)
    assert [v["code_element"] for v in variants] == [
        "BAT-050-101",
        "BAT-050-102",
        "BAT-050-103",
    ]
    assert variants[1]["titre"] == "Chambre 102"
    assert all(v["categorie"] == "Chambres" for v in variants)
    assert get_path(variants[2], "specs_electriques.tension") == "230V"
    assert all(v["parent_element_id"] == 7 for v in variants)


def test_custom_code_template():
    source = make_source()
    payload = ElementDuplicateRequest(
        code_template="BAT-050-X{suffixe}",
        batch_variations=[BatchVariation(suffixe_code="9", champ="titre", valeur="T9")],
    )
    variants = build_duplicates(source, payload)
    assert variants[0]["code_element"] == "BAT-050-X9"


def test_duplicate_requires_code():
    source = make_source()
    with pytest.raises(ValueError):
        build_duplicates(source, ElementDuplicateRequest())


def test_duplicate_rejects_repeated_codes():
    source = make_source()
    payload = ElementDuplicateRequest(
        batch_variations=[
            BatchVariation(suffixe_code="101", champ="titre", valeur="A"),
            BatchVariation(suffixe_code="101", champ="titre", valeur="B"),
        ]
    )
    with pytest.raises(ValueError):
        build_duplicates(source, payload)
