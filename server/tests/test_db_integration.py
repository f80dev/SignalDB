from __future__ import annotations

import os
import uuid
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL"),
    reason="set TEST_DATABASE_URL to run database integration tests",
)


@pytest.fixture()
def db():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.config import settings

    engine = create_engine(settings.database_uri)
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


def test_yaml_import_rolls_back_and_upserts_all_items(db):
    import yaml

    from sqlalchemy import func, select

    from app.models import ElementSignaletique
    from app.services import yaml_service

    yaml_path = Path(__file__).resolve().parents[2] / "db" / "elements_signaletique_hopital.yaml"
    document = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    expected = len(document["bons_a_tirer"])

    rows, errors = yaml_service.build_rows(document)
    assert errors == []
    assert len(rows) == expected
    rows, ai_used, warnings = yaml_service.apply_ai_enrichment(rows, None)
    assert ai_used is False
    assert warnings == []

    created, updated, upsert_errors, items = yaml_service.upsert_rows(
        db, yaml_service.clean_rows(rows)
    )
    db.commit()
    assert upsert_errors == []
    assert created + updated == expected
    assert len(items) == expected

    count = db.scalar(
        select(func.count())
        .select_from(ElementSignaletique)
        .where(ElementSignaletique.code_element.in_([row["code_element"] for row in rows]))
    )
    assert count == expected

    sample = db.scalar(
        select(ElementSignaletique).where(ElementSignaletique.code_element == "BAT-010")
    )
    assert sample is not None
    assert sample.categorie.startswith("Signalétique")
    assert sample.environnement in ("INTERIEUR", "EXTERIEUR", "MIXTE")
    assert sample.mode_pose in (
        "MURAL",
        "DRAPEAU",
        "SUSPENDU",
        "AUTOPORTANT",
        "VITROPHANIE",
        "SOL",
        "PLAFOND",
        "FACADE",
        "MAIN_COURANTE",
    )


def test_excel_export_three_sheets_with_disposable_project(db):
    from openpyxl import load_workbook

    from app.models import ElementSignaletique, Implantation, Plan, Projet
    from app.services.excel_service import generate_export

    reference = f"ZZ-TEST-{uuid.uuid4().hex[:8]}"
    projet = Projet(reference_affaire=reference, nom="Projet de test Excel")
    db.add(projet)
    db.flush()

    element = ElementSignaletique(
        code_element=f"ZZTEST-{uuid.uuid4().hex[:8]}",
        categorie="Test",
        titre="Elément de test",
        environnement="INTERIEUR",
        mode_pose="MURAL",
        prix_unitaire_ref_ht=10,
    )
    db.add(element)
    db.flush()

    plan = Plan(
        projet_id=projet.id,
        code_plan="PLAN-P01",
        indice="00",
        niveau="RDC",
        intitule="Plan test",
        emprise_cad_svg={"width": 100, "height": 100, "dpi": 72},
    )
    db.add(plan)
    db.flush()

    implantation = Implantation(
        projet_id=projet.id,
        element_id=element.id,
        plan_id=plan.id,
        code_implantation=f"{reference}-001",
        quantite=2,
        coord_x=10,
        coord_y=20,
        contenu_specifique={"texte": "Chambre 101"},
        statut="BAT_VALIDE",
    )
    db.add(implantation)
    db.commit()

    stream = generate_export(db, projet)
    wb = load_workbook(stream)
    assert wb.sheetnames == [
        "Détail Implantations",
        "Synthèse Quantitative",
        "Synthèse par Plan",
    ]
    detail = wb["Détail Implantations"]
    headers = [cell.value for cell in detail[1]]
    assert "contenu_specifique" in headers
    assert detail.max_row == 2
    row = [cell.value for cell in detail[2]]
    assert "Chambre 101" in row
    assert detail.freeze_panes == "A2"
    assert detail.auto_filter.ref is not None

    synthese = wb["Synthèse Quantitative"]
    assert synthese.max_row == 2
    plan_sheet = wb["Synthèse par Plan"]
    assert plan_sheet.max_row == 2


def test_svg_export_returns_illustrator_ready_document(db):
    from app.models import ElementSignaletique, Implantation, Plan, Projet
    from app.routers.exports import export_plan_svg

    reference = f"ZZ-TEST-{uuid.uuid4().hex[:8]}"
    projet = Projet(reference_affaire=reference, nom="Projet de test SVG")
    db.add(projet)
    db.flush()

    element = ElementSignaletique(
        code_element=f"ZZTEST-{uuid.uuid4().hex[:8]}",
        code_support="CS",
        categorie="Test",
        titre="Elément de test",
        environnement="INTERIEUR",
        mode_pose="MURAL",
    )
    db.add(element)
    db.flush()

    plan = Plan(
        projet_id=projet.id,
        code_plan="PLAN-P01",
        indice="00",
        niveau="RDC",
        intitule="Plan test",
        emprise_cad_svg={"width": 1000, "height": 500, "dpi": 254},
    )
    db.add(plan)
    db.flush()

    implantation = Implantation(
        projet_id=projet.id,
        element_id=element.id,
        plan_id=plan.id,
        code_implantation=f"{reference}-001",
        quantite=2,
        coord_x=120,
        coord_y=340,
        angle_deg=45,
        contenu_specifique={"texte": "Chambre 101"},
        statut="VALIDE_MOA",
    )
    db.add(implantation)
    db.commit()

    response = export_plan_svg(
        plan_id=plan.id, fond=False, y_axis="down", statuts=None, db=db
    )
    assert response.media_type == "image/svg+xml"
    assert "PLAN-P01_implantations.svg" in response.headers["content-disposition"]

    svg = response.body.decode("utf-8")
    assert svg.startswith("<?xml")
    assert 'viewBox="0 0 1000 500"' in svg
    assert '<g id="MARQUEURS">' in svg
    assert f'id="IMP-{reference}-001"' in svg
    assert "CS" in svg
    assert "Chambre 101" in svg
    assert "VALIDE_MOA" in svg


CHARTE_COMPLETE = {
    "version": 1,
    "polices": [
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
    "couleurs": [
        {
            "nom": "Bleu Hôpital",
            "hex": "#1B5EA8",
            "usages": ["Titres"],
            "reference": "Pantone 7409 C",
            "ordre": 0,
        }
    ],
    "pictogrammes": [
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
}


def test_projet_charte_is_persisted_and_read_back(db):
    from app.routers.projets import create_projet, update_projet
    from app.schemas.projets import ProjetCreate, ProjetUpdate

    reference = f"ZZ-TEST-{uuid.uuid4().hex[:8]}"
    created = create_projet(
        ProjetCreate(reference_affaire=reference, nom="Projet charte"), db=db
    )

    updated = update_projet(
        created.id, ProjetUpdate(nuancier_charte=CHARTE_COMPLETE), db=db
    )
    assert updated.nuancier_charte == CHARTE_COMPLETE

    reloaded = update_projet(
        created.id, ProjetUpdate(nom="Projet charte renommé"), db=db
    )
    assert reloaded.nuancier_charte == CHARTE_COMPLETE


def test_projet_charte_keeps_legacy_flat_keys(db):
    from app.models import Projet
    from app.routers.projets import update_projet
    from app.schemas.projets import ProjetUpdate
    from app.services.charte import empty_nuancier

    reference = f"ZZ-TEST-{uuid.uuid4().hex[:8]}"
    projet = Projet(
        reference_affaire=reference,
        nom="Projet charte legacy",
        nuancier_charte={"KANDINSKY": "Pantone 7409 C"},
    )
    db.add(projet)
    db.commit()

    updated = update_projet(
        projet.id, ProjetUpdate(nuancier_charte=empty_nuancier()), db=db
    )
    assert updated.nuancier_charte["KANDINSKY"] == "Pantone 7409 C"
    assert updated.nuancier_charte["couleurs"] == []
