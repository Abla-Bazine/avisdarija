"""Tests du modele exporte pour l'API (api/model/) : il doit etre utilisable et assez bon."""
import json

import joblib
import numpy as np
import pytest

from conftest import MODELE

pytestmark = pytest.mark.skipif(not MODELE.exists(), reason="lancer d'abord dvc repro + src.promote")


@pytest.fixture(scope="module")
def modele():
    return joblib.load(MODELE)


@pytest.fixture(scope="module")
def meta():
    return json.loads((MODELE.parent / "meta.json").read_text(encoding="utf-8"))


def test_qualite_minimale(meta):
    assert meta["metriques"]["mdmd_macro_f1"] >= 0.65


def test_probabilites(modele):
    p = modele.predict_proba(["khdma mzyana", "ما عجبنيش", "ok"])
    assert p.shape == (3, 3)
    assert np.allclose(p.sum(1), 1)


def test_insensible_aux_repetitions(modele):
    """Le nettoyage fait partie du pipeline : 'bzaaaaf' et 'bzaf' donnent le meme resultat."""
    a, b = modele.predict_proba(["mzyan bzaaaaaf", "mzyan bzaf"])
    assert np.allclose(a, b)


@pytest.mark.parametrize("texte, attendu", [
    ("tbarklah 3likom khdma n9iya chokran bzaf", "positif"),
    ("الله يبارك فيكم شكرا بزاف", "positif"),
])
def test_cas_evidents(modele, meta, texte, attendu):
    assert meta["classes"][int(modele.predict([texte])[0])] == attendu
