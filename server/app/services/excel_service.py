from __future__ import annotations

import io
import json
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models import Projet


@dataclass
class SheetSpec:
    name: str
    headers: list[str]
    rows: list[list[Any]]


DETAIL_SQL = text(
    """
    SELECT v.*, i.contenu_specifique
    FROM v_implantations_detail v
    LEFT JOIN implantations i
           ON i.code_implantation = v.code_implantation
          AND i.projet_id = :projet_id
    WHERE v.reference_affaire = :reference
    ORDER BY v.code_plan NULLS LAST, v.code_implantation
    """
)

SYNTHESE_PROJET_SQL = text(
    """
    SELECT * FROM v_synthese_quantitatif_projet
    WHERE reference_affaire = :reference
    ORDER BY code_element
    """
)

SYNTHESE_PLAN_SQL = text(
    """
    SELECT * FROM v_synthese_par_plan
    WHERE reference_affaire = :reference
    ORDER BY niveau, code_plan, code_element
    """
)


def _cell_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bool):
        return value
    return value


def flatten_contenu(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, dict):
        texte = value.get("texte")
        if isinstance(texte, str) and texte.strip():
            return texte.strip()
        if texte is not None:
            return str(texte)
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


def _rows_from_result(result: Any, extra: dict[str, Any] | None = None) -> tuple[list[str], list[list[Any]]]:
    headers = list(result.keys())
    rows: list[list[Any]] = []
    for mapping in result.mappings():
        row = []
        for header in headers:
            value = mapping.get(header)
            if header == "contenu_specifique":
                value = flatten_contenu(value)
            row.append(_cell_value(value))
        rows.append(row)
    if extra:
        for header, value in extra.items():
            if header not in headers:
                headers.append(header)
                for row in rows:
                    row.append(value)
    return headers, rows


def build_workbook(sheets: list[SheetSpec]) -> io.BytesIO:
    wb = Workbook()
    default_ws = wb.active
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for index, sheet in enumerate(sheets):
        if index == 0 and default_ws is not None:
            ws = default_ws
            ws.title = sheet.name
        else:
            ws = wb.create_sheet(sheet.name)
        ws.append(sheet.headers)
        for row in sheet.rows:
            ws.append([_cell_value(value) for value in row])

        for cell in ws[1]:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment

        ws.freeze_panes = "A2"
        if sheet.headers:
            last_col = get_column_letter(len(sheet.headers))
            last_row = max(len(sheet.rows) + 1, 2)
            ws.auto_filter.ref = f"A1:{last_col}{last_row}"

        for column_index, header in enumerate(sheet.headers, start=1):
            width = len(str(header))
            for row in sheet.rows:
                value = row[column_index - 1] if column_index - 1 < len(row) else None
                if value is not None:
                    width = max(width, len(str(value)))
            ws.column_dimensions[get_column_letter(column_index)].width = min(
                max(width + 2, 10), 60
            )

    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream


def collect_sheets(db: Session, projet: Projet) -> list[SheetSpec]:
    reference = projet.reference_affaire
    detail = db.execute(DETAIL_SQL, {"reference": reference, "projet_id": projet.id})
    detail_headers, detail_rows = _rows_from_result(detail)

    synthese = db.execute(SYNTHESE_PROJET_SQL, {"reference": reference})
    synthese_headers, synthese_rows = _rows_from_result(synthese)

    par_plan = db.execute(SYNTHESE_PLAN_SQL, {"reference": reference})
    plan_headers, plan_rows = _rows_from_result(par_plan)

    return [
        SheetSpec("Détail Implantations", detail_headers, detail_rows),
        SheetSpec("Synthèse Quantitative", synthese_headers, synthese_rows),
        SheetSpec("Synthèse par Plan", plan_headers, plan_rows),
    ]


def generate_export(db: Session, projet: Projet) -> io.BytesIO:
    return build_workbook(collect_sheets(db, projet))
