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
def element_with_implantation(client):
    """Crée un élément + une implantation jetables."""
    from app.database import SessionLocal
    from app.models import ElementSignaletique, Implantation, Projet

    code = f"ZZ-DEL-{uuid.uuid4().hex[:8]}"
    session = SessionLocal()
    try:
        projet = Projet(reference_affaire=f"ZZ-DEL-{uuid.uuid4().hex[:8]}", nom="Projet test")
        session.add(projet)
        session.flush()

        element = ElementSignaletique(
            code_element=code,
            categorie="Test suppression",
            titre="Élément de test",
            mode_pose="MURAL",
        )
        session.add(element)
        session.flush()

        implantation = Implantation(
            projet_id=projet.id,
            element_id=element.id,
            code_implantation=f"{code}-001",
            quantite=1,
        )
        session.add(implantation)
        session.commit()
        session.refresh(element)
        session.refresh(implantation)
        yield element.id, implantation.id, code
    finally:
        session.query(Implantation).filter(Implantation.code_implantation == f"{code}-001").delete()
        session.query(ElementSignaletique).filter(ElementSignaletique.code_element == code).delete()
        session.query(Projet).filter(Projet.reference_affaire.like("ZZ-DEL-%")).delete()
        session.commit()
        session.close()


def test_delete_element_referenced_returns_409(client, element_with_implantation):
    element_id, _implantation_id, code = element_with_implantation

    response = client.delete(f"/api/elements/{element_id}")

    assert response.status_code == 409
    detail = response.json()["detail"]
    assert detail["conflicts"] == [f"{code}-001"]
    assert "implantation" in detail["message"]
    # L'élément et l'implantation sont intacts.
    assert client.get(f"/api/elements/{element_id}").status_code == 200


def test_delete_element_force_removes_implantations(client, element_with_implantation):
    element_id, implantation_id, code = element_with_implantation

    response = client.delete(f"/api/elements/{element_id}", params={"force": "true"})

    assert response.status_code == 204, response.text
    assert client.get(f"/api/elements/{element_id}").status_code == 404

    from app.database import SessionLocal
    from app.models import Implantation

    session = SessionLocal()
    try:
        assert (
            session.query(Implantation)
            .filter(Implantation.id == implantation_id)
            .first()
            is None
        )
    finally:
        session.close()
