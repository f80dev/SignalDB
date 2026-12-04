from __future__ import annotations

import os
import uuid

import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL"),
    reason="set TEST_DATABASE_URL to run database integration tests",
)


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def element_id(client):
    """Crée un élément jetable et le supprime à la fin du test."""
    from app.database import SessionLocal
    from app.models import ElementSignaletique

    code = f"ZZ-3D-{uuid.uuid4().hex[:8]}"
    session = SessionLocal()
    try:
        element = ElementSignaletique(
            code_element=code,
            categorie="Test 3D",
            titre="Élément de test 3D",
            mode_pose="MURAL",
            dimensions_mm={"largeur_mm": 400, "hauteur_mm": 200, "profondeur_mm": 20},
        )
        session.add(element)
        session.commit()
        session.refresh(element)
        yield element.id
    finally:
        session.query(ElementSignaletique).filter(
            ElementSignaletique.code_element == code
        ).delete()
        session.commit()
        session.close()


def test_generate_read_and_delete_modele_3d(client, element_id):
    generated = client.post(f"/api/elements/{element_id}/modele-3d")
    assert generated.status_code == 200, generated.text
    payload = generated.json()
    assert payload["element_id"] == element_id
    assert "v " in payload["obj"]
    assert "f " in payload["obj"]
    assert payload["palette"]

    fetched = client.get(f"/api/elements/{element_id}/modele-3d")
    assert fetched.status_code == 200
    assert fetched.json()["obj"] == payload["obj"]

    detail = client.get(f"/api/elements/{element_id}").json()
    assert detail["has_modele_3d"] is True

    deleted = client.delete(f"/api/elements/{element_id}/modele-3d")
    assert deleted.status_code == 204
    assert client.get(f"/api/elements/{element_id}/modele-3d").status_code == 404
    assert client.get(f"/api/elements/{element_id}").json()["has_modele_3d"] is False


def test_upload_obj_replaces_modele_3d(client, element_id):
    obj = "\n".join(
        [
            "o test",
            "g piece",
            "v 0 0 0",
            "v 0.1 0 0",
            "v 0.1 0.1 0",
            "v 0 0.1 0",
            "f 1 4 3 2",
        ]
    )
    response = client.post(
        f"/api/elements/{element_id}/modele-3d/upload",
        files={"file": ("modele.obj", obj, "text/plain")},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert "v 0.1 0 0" in payload["obj"]
    assert payload["meta"]["source"] == "upload"
