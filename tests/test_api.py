"""Tests de l'API : contrat de reponse, validation, cle d'API, limite de debit, erreurs."""
import pytest
from fastapi.testclient import TestClient

from conftest import MODELE

pytestmark = pytest.mark.skipif(not MODELE.exists(), reason="lancer d'abord dvc repro + src.promote")
CLE = {"X-API-Key": "cle-de-test"}


@pytest.fixture(scope="module")
def client():
    from api.app.main import app
    with TestClient(app) as c:
        yield c


def test_health_sans_cle(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["statut"] == "ok"


def test_predict(client):
    r = client.post("/v1/predict", json={"texte": "khdma mzyana tbarklah 3likom"}, headers=CLE)
    assert r.status_code == 200
    d = r.json()
    assert d["sentiment"] in {"negatif", "neutre", "positif"}
    assert abs(sum(d["probabilites"].values()) - 1) < 1e-3
    assert d["ecriture"] == "arabizi" and d["n_mots"] == 4 and len(d["id_requete"]) == 12


def test_predict_arabe(client):
    r = client.post("/v1/predict", json={"texte": "خدمة مزيانة بزاف"}, headers=CLE)
    assert r.status_code == 200 and r.json()["ecriture"] == "arabe"


def test_explain_renvoie_des_mots(client):
    r = client.post("/v1/explain", json={"texte": "chokran bzaf 3la lkhdma"}, headers=CLE)
    assert r.status_code == 200
    mots = [m["mot"] for m in r.json()["mots"]]
    assert set(mots) <= {"chokran", "bzaf", "3la", "lkhdma"} and mots


@pytest.mark.parametrize("entete", [{}, {"X-API-Key": "mauvaise-cle"}])
def test_cle_obligatoire(client, entete):
    assert client.post("/v1/predict", json={"texte": "salam"}, headers=entete).status_code == 401


@pytest.mark.parametrize("corps", [{"texte": ""}, {"texte": "   "}, {"texte": "a" * 1001}, {"autre": "x"}, {}])
def test_entrees_invalides_422(client, corps):
    assert client.post("/v1/predict", json=corps, headers=CLE).status_code == 422


def test_limite_de_debit(client):
    from api.app import security
    ancienne = security.limite.par_minute
    security.limite.par_minute = 2
    security.limite.appels.clear()
    try:
        codes = [client.post("/v1/predict", json={"texte": "salam"}, headers=CLE).status_code
                 for _ in range(3)]
        assert codes == [200, 200, 429]
    finally:
        security.limite.par_minute = ancienne
        security.limite.appels.clear()
