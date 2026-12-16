"""Le nettoyage doit ramener les variantes d'ecriture de la darija a une seule forme."""
import pytest

from src.text_clean import ecriture, nettoyer


@pytest.mark.parametrize("brut, attendu", [
    ("Bzaaaaf MZYAN", "bzaf mzyan"),               # repetitions et majuscules
    ("مزيّـــان", "مزيان"),                          # shadda et tatweel
    ("أحسن خدمة", "احسن خدمه"),                     # hamza et ta marbuta
    ("voir http://exemple.ma @orange", "voir"),     # liens et mentions
    ("  khdma   zwina  ", "khdma zwina"),           # espaces
])
def test_nettoyer(brut, attendu):
    assert nettoyer(brut) == attendu


def test_chiffres_arabizi_conserves():
    assert nettoyer("3lik 7ta 9alb") == "3lik 7ta 9alb"


@pytest.mark.parametrize("texte, attendu", [
    ("khdma mzyana", "arabizi"), ("خدمة مزيانة", "arabe"), ("123 !!", "arabizi")])
def test_ecriture(texte, attendu):
    assert ecriture(texte) == attendu
