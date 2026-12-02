from __future__ import annotations

import base64
import re
from types import SimpleNamespace

from app.services.svg_export import Marker, build_plan_svg


def _plan(width: int = 1600, height: int = 1200, dpi: int = 300):
    return SimpleNamespace(
        code_plan="PLAN-P01",
        niveau="RDC",
        intitule="Plan test",
        echelle="1:100",
        emprise_cad_svg={"width": width, "height": height, "dpi": dpi},
    )


def _markers():
    return [
        Marker(
            code_implantation="REF-BAT-010-001",
            code_support="CS",
            libelle="LETTRES",
            x=100.0,
            y=200.0,
            angle_deg=45.0,
            quantite=2,
            statut="VALIDE_MOA",
            texte="Chambre 101",
        ),
        Marker(
            code_implantation="REF-BAT-010-002",
            code_support="PS",
            libelle="PLACARD",
            x=400.0,
            y=600.0,
            angle_deg=0.0,
            quantite=1,
            statut="BROUILLON",
        ),
    ]


def test_svg_is_sized_in_millimetres():
    svg = build_plan_svg(_plan(), _markers())
    # 1600 px a 300 dpi => 1600 * 25.4 / 300 = 135,466 mm
    assert 'width="135.467mm"' in svg
    assert 'height="101.6mm"' in svg
    assert 'viewBox="0 0 1600 1200"' in svg


def test_svg_contains_layers_markers_and_escaped_text():
    svg = build_plan_svg(_plan(), _markers())
    assert '<g id="FOND">' not in svg
    assert '<g id="MARQUEURS">' in svg
    assert '<g id="ETIQUETTES">' in svg
    assert '<g id="INFOS">' in svg
    assert 'id="IMP-REF-BAT-010-001"' in svg
    assert "Chambre 101" in svg
    assert "x2" in svg


def test_svg_escapes_xml_special_characters():
    marker = Marker(
        code_implantation="A&B",
        code_support="<X>",
        libelle="T",
        x=1.0,
        y=2.0,
        angle_deg=0.0,
        texte="R&D <100>",
    )
    svg = build_plan_svg(_plan(), [marker])
    assert "&amp;" in svg
    assert "&lt;X&gt;" in svg
    assert "<X>" not in svg


def test_svg_embeds_background_as_data_uri():
    svg = build_plan_svg(_plan(), _markers(), background=b"\x89PNG-fake")
    assert '<g id="FOND">' in svg
    encoded = base64.b64encode(b"\x89PNG-fake").decode("ascii")
    assert f"data:image/png;base64,{encoded}" in svg


def test_svg_flips_y_axis_on_request():
    down = build_plan_svg(_plan(), _markers())
    up = build_plan_svg(_plan(), _markers(), y_axis="up")
    assert 'translate(100,200)' in down
    assert 'translate(100,1000)' in up
    assert 'rotate(45)' in down
    assert 'rotate(-45)' in up


def test_svg_markers_are_positioned_in_plan_coordinates():
    svg = build_plan_svg(_plan(), _markers())
    positions = re.findall(r'translate\(([-0-9.]+),([-0-9.]+)\)', svg)
    assert ("100", "200") in positions
    assert ("400", "600") in positions
