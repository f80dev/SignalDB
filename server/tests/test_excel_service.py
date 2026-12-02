from __future__ import annotations

import io

from openpyxl import load_workbook

from app.services.excel_service import SheetSpec, build_workbook, flatten_contenu


def test_workbook_formatting():
    sheets = [
        SheetSpec(
            "Détail Implantations",
            ["code_implantation", "titre", "contenu_specifique"],
            [
                ["788393-BAT-010-001", "LETTRES", "Accueil"],
                ["788393-BAT-010-002", "LETTRES", None],
            ],
        ),
        SheetSpec("Synthèse Quantitative", ["code_element", "quantite"], [["BAT-010", 3]]),
        SheetSpec("Synthèse par Plan", ["code_plan", "nb"], [["PLAN-P01", 2]]),
    ]
    stream = build_workbook(sheets)
    stream.seek(0)
    wb = load_workbook(stream)
    assert wb.sheetnames == [
        "Détail Implantations",
        "Synthèse Quantitative",
        "Synthèse par Plan",
    ]
    ws = wb["Détail Implantations"]
    assert ws["A1"].font.bold is True
    assert ws.freeze_panes == "A2"
    assert ws.auto_filter.ref == "A1:C3"
    assert ws.column_dimensions["A"].width >= 10
    assert ws.max_row == 3


def test_flatten_contenu():
    assert flatten_contenu({"texte": "Chambre 101"}) == "Chambre 101"
    assert flatten_contenu({"autre": 1}).startswith("{")
    assert flatten_contenu(None) is None
    assert flatten_contenu("raw") == "raw"
