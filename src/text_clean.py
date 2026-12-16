"""Normalisation de la darija, en ecriture arabe comme en arabizi.

La darija n'a pas d'orthographe fixe : "mzyan", "mzian", "مزيان" ou "bzaaaf" designent
les memes mots. On reduit ces variantes avant de calculer les n-grammes de caracteres.
Ce module est partage par le pipeline et par l'API : une seule definition du nettoyage.
"""
import re

_URL = re.compile(r"https?://\S+|www\.\S+")
_MENTION = re.compile(r"@\w+")
_HARAKAT = re.compile(r"[ً-ْٰ]")  # voyelles courtes, shadda, soukoun
_TATWEEL = "ـ"
_REPETITION = re.compile(r"(.)\1{2,}")  # 3 lettres identiques ou plus
_ESPACES = re.compile(r"\s+")
_ARABE = re.compile(r"[؀-ۿ]")
_LATIN = re.compile(r"[A-Za-z]")

# Variantes de lettres arabes ramenees a une forme unique.
_LETTRES = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ى": "ي", "ئ": "ي", "ؤ": "و", "ة": "ه",
    "ڭ": "گ", "ݣ": "گ",
})


def nettoyer(texte: str) -> str:
    """Retourne le texte normalise (minuscules, lettres unifiees, repetitions reduites)."""
    t = str(texte).lower()
    t = _URL.sub(" ", t)
    t = _MENTION.sub(" ", t)
    t = t.replace("#", " ")
    t = _HARAKAT.sub("", t).replace(_TATWEEL, "")
    t = t.translate(_LETTRES)
    t = _REPETITION.sub(r"\1", t)  # "bzaaaf" -> "bzaf", "hhhhh" -> "h"
    return _ESPACES.sub(" ", t).strip()


def ecriture(texte: str) -> str:
    """'arabe' si les lettres arabes dominent, sinon 'arabizi' (darija en lettres latines)."""
    n_ar = len(_ARABE.findall(str(texte)))
    n_la = len(_LATIN.findall(str(texte)))
    return "arabe" if n_ar >= n_la and n_ar > 0 else "arabizi"
