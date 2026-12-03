from __future__ import annotations

from types import SimpleNamespace

from app.services import implantation_ai


def _element(code: str, **kwargs):
    defaults = {
        "code_element": code,
        "code_support": "SUP-1",
        "categorie": "Panneau directionnel",
        "titre": "Panneau directionnel",
        "environnement": "INTERIEUR",
        "mode_pose": "MURAL",
        "dimensions_mm": {"largeur_mm": 400},
        "hauteur_pose_pmr_mm": 2200,
        "est_modulable": True,
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


def test_render_template_replaces_placeholders():
    template = "plan={{plan_base64}} csv={{csv_elements}} type={{type_batiment}}"
    result = implantation_ai.render_template(
        template,
        {"plan_base64": "AAA", "csv_elements": "a,b", "type_batiment": "hopital"},
    )
    assert result == "plan=AAA csv=a,b type=hopital"


def test_render_template_ignores_unknown_placeholder():
    assert implantation_ai.render_template("x={{unknown}}", {}) == "x="


def test_build_elements_csv_has_header_and_rows():
    csv_text = implantation_ai.build_elements_csv([_element("BAT-001")])
    lines = csv_text.strip().split("\n")
    assert lines[0].split(",")[0] == "code_element"
    assert "BAT-001" in lines[1]


def test_parse_yaml_response_list_root():
    items = implantation_ai.parse_yaml_response(
        "- reference: BAT-001\n  position_x_pct: 10\n  position_y_pct: 20\n"
    )
    assert items == [{"reference": "BAT-001", "position_x_pct": 10, "position_y_pct": 20}]


def test_parse_yaml_response_named_key():
    items = implantation_ai.parse_yaml_response(
        "implantations:\n  - reference: BAT-002\n"
    )
    assert items == [{"reference": "BAT-002"}]


def test_parse_yaml_response_strips_code_fence():
    items = implantation_ai.parse_yaml_response(
        "```yaml\nimplantations:\n  - reference: BAT-003\n```"
    )
    assert items == [{"reference": "BAT-003"}]


def test_parse_yaml_response_invalid():
    try:
        implantation_ai.parse_yaml_response("   ")
    except implantation_ai.AiGenerationError:
        return
    raise AssertionError("expected AiGenerationError")


def test_normalize_item_maps_fields():
    item = implantation_ai.normalize_item(
        {
            "reference": "BAT-001",
            "objectif": "orienter",
            "position_x_pct": "15,5",
            "position_y_pct": 82,
            "hauteur_mm": "2200",
            "orientation_deg": 90,
            "justification": "en entrée",
        }
    )
    assert item is not None
    assert item["reference"] == "BAT-001"
    assert item["objectif"] == "orienter"
    assert item["position_x_pct"] == 15.5
    assert item["position_y_pct"] == 82.0
    assert item["hauteur_mm"] == 2200
    assert item["orientation_deg"] == 90.0


def test_normalize_item_position_mapping():
    item = implantation_ai.normalize_item(
        {"reference": "BAT-001", "position": {"x": 10, "y": 20}}
    )
    assert item is not None
    assert item["position_x_pct"] == 10.0
    assert item["position_y_pct"] == 20.0


def test_normalize_item_without_reference():
    assert implantation_ai.normalize_item({"objectif": "rien"}) is None


def test_match_element_is_case_insensitive():
    element = _element("BAT-001")
    index = implantation_ai.build_elements_index([element])
    assert implantation_ai.match_element("bat-001", index) is element
    assert implantation_ai.match_element("BAT-999", index) is None


def test_percent_to_pixels_uses_plan_emprise():
    plan = SimpleNamespace(
        emprise_cad_svg={"width": 1000, "height": 500, "dpi": 96}
    )
    x, y = implantation_ai.percent_to_pixels(50, 50, plan)
    assert x == 500
    assert y == 250
