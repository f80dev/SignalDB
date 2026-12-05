from __future__ import annotations

from app.services.yaml_service import (
    INTERNAL_LOCALISATION,
    build_rows,
    clean_rows,
    heuristic_enrichment,
    map_detailed_item,
    map_item,
    parse_dimensions,
)


def test_map_item_full():
    item = {
        "numero": "010",
        "categorie": "Signalétique extérieure",
        "code_support": "E",
        "titre": "LETTRES RELIEF AUVENT",
        "specifications_techniques": {
            "support": "Tôle TEZ",
            "decoration": {"logo": "RAL 1003", "lettres": "RAL 9010"},
            "dimensions": {"hauteur_logo_mm": 450, "autres_cotes_mm": [150, 360]},
            "typographie": "Omnes Semi-Bold",
            "fixation": {"type": "Mécanique", "visserie": "invisible"},
            "localisation": "En hauteur sur auvent",
            "quantite": "Suivant détail",
        },
    }
    row = map_item(item)
    assert row["code_element"] == "BAT-010"
    assert row["code_support"] == "E"
    assert row["support_materiau"] == "Tôle TEZ"
    assert row["decoration_standard"] == "RAL 1003 ; RAL 9010"
    assert row["dimensions_mm"] == {
        "hauteur_logo_mm": 450,
        "autres_cotes_mm": [150, 360],
    }
    assert row["fixation_standard"] == "Mécanique ; invisible"
    assert row["environnement"] == "EXTERIEUR"
    assert row["mode_pose"] == "MURAL"
    assert row[INTERNAL_LOCALISATION] == "En hauteur sur auvent"


def test_map_item_without_specs():
    item = {
        "numero": "037",
        "categorie": "Identifications",
        "titre": "IDENTIFICATION DES SALLES D'INTERVENTION",
    }
    row = map_item(item)
    assert row["code_element"] == "BAT-037"
    assert row["code_support"] is None
    assert row["dimensions_mm"] == {}
    assert row["environnement"] == "INTERIEUR"
    assert row["mode_pose"] == "MURAL"
    assert row["hauteur_pose_pmr_mm"] is None
    assert row["est_modulable"] is False


def test_dimensions_string_parsing():
    dims = parse_dimensions({"dimensions_mm": "650 x 650"})
    assert dims == {"brut": "650 x 650", "largeur_mm": 650, "hauteur_mm": 650}


def test_map_detailed_item_extracts_charter_references():
    item = {
        "code": "PLA-01",
        "nom": "Plaque de porte",
        "description": "Plaque signalétique de porte de chambre",
        "description_support": "Aluminium anodisé, sérigraphie recto",
        "graphisme": {
            "couleurs": [
                {"zone": "fond", "reference": "#0055A4"},
                {"zone": "texte", "reference": "RAL 9003"},
            ],
            "images": [
                {
                    "nom": "Pictogramme chambre",
                    "chemin": "pictos/chambre.svg",
                    "format": "svg",
                    "variante": "mono",
                }
            ],
        },
    }

    row = map_detailed_item(item)

    assert row["description_support"] == "Aluminium anodisé, sérigraphie recto"
    assert row["couleurs_ref"] == [
        {"nom": "fond", "hex": "#0055A4", "reference": None},
        {"nom": "texte", "hex": None, "reference": "RAL 9003"},
    ]
    assert row["images_ref"] == [
        {
            "nom": "Pictogramme chambre",
            "chemin": "pictos/chambre.svg",
            "format": "svg",
            "variante": "mono",
        }
    ]


def test_map_detailed_item_falls_back_on_description_for_support():
    row = map_detailed_item(
        {"code": "PLA-02", "nom": "Plaque", "description": "Plaque en plexiglass"}
    )

    assert row["description_support"] == "Plaque en plexiglass"
    assert row["couleurs_ref"] is None
    assert row["images_ref"] is None


def test_heuristics_vitrophanie():
    row = {
        "titre": "BANDES DE VIGILANCE",
        "categorie": "Signalétique extérieure / Vitrophanie",
        "code_support": "BV",
        "support_materiau": "Ultraclear",
        "decoration_standard": "Impression numérique en vitrophanie",
        "dimensions_mm": {"hauteurs_pose_sol_mm": [1100, 1600]},
        INTERNAL_LOCALISATION: "Sur vitre à 1100 et 1600 mm hauteur du sol, pose extérieure",
    }
    enriched = heuristic_enrichment(row)
    assert enriched["environnement"] == "EXTERIEUR"
    assert enriched["mode_pose"] == "VITROPHANIE"
    assert enriched["hauteur_pose_pmr_mm"] == 1100


def test_heuristics_height_from_localisation():
    row = {
        "titre": "BALISES",
        "categorie": "Directionnel",
        "dimensions_mm": {},
        INTERNAL_LOCALISATION: "Sur poteaux (hauteur 900 à 1300 mm)",
    }
    assert heuristic_enrichment(row)["hauteur_pose_pmr_mm"] == 900


def test_modulable_detection():
    row = {"titre": "PLAQUE MODULABLE CHAMBRE", "categorie": "Chambres"}
    assert heuristic_enrichment(row)["est_modulable"] is True


def test_build_rows_reports_errors_and_duplicates():
    document = {
        "bons_a_tirer": [
            {"numero": "010", "categorie": "C", "titre": "T1"},
            {"numero": "010", "categorie": "C", "titre": "T2"},
            {"numero": "", "categorie": "C", "titre": "T3"},
            "not-a-mapping",
        ]
    }
    rows, errors = build_rows(document)
    assert len(rows) == 1
    assert len(errors) == 3


def test_clean_rows_strips_internal_keys():
    row = map_item(
        {"numero": "011", "categorie": "C", "titre": "T", "specifications_techniques": {}}
    )
    cleaned = clean_rows([row])
    assert INTERNAL_LOCALISATION not in cleaned[0]
    assert cleaned[0]["code_element"] == "BAT-011"
