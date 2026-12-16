"""Construction des pipelines : texte brut -> nettoyage -> n-grammes TF-IDF -> classifieur.

Le pipeline complet est enregistre d'un bloc (MLflow, puis api/model/) : l'API lui donne
le texte tel que le client l'a ecrit, sans rien recoder.
"""
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.feature_selection import SelectKBest, chi2
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer

from src.text_clean import nettoyer


def selectionner_texte(X):
    """Accepte une liste de textes ou un DataFrame avec une colonne 'texte' (appel pyfunc MLflow)."""
    if isinstance(X, pd.DataFrame):
        return X["texte"].astype(str).tolist()
    return [str(x) for x in X]


def en_dense(X):
    """L'EBM attend une matrice dense : on ne densifie qu'apres la selection des 300 n-grammes."""
    return X.toarray()


def vectoriseur(f: dict) -> TfidfVectorizer:
    return TfidfVectorizer(preprocessor=nettoyer, analyzer="char_wb",
                           ngram_range=(f["ngram_min"], f["ngram_max"]),
                           min_df=f["min_df"], max_features=f["max_features"], sublinear_tf=True)


def pipeline_texte(f: dict, classifieur) -> Pipeline:
    return Pipeline([
        ("texte", FunctionTransformer(selectionner_texte)),
        ("tfidf", vectoriseur(f)),
        ("clf", classifieur),
    ])


def pipeline_ebm(f: dict, k: int, ebm) -> Pipeline:
    return Pipeline([
        ("texte", FunctionTransformer(selectionner_texte)),
        ("tfidf", vectoriseur(f)),
        ("selection", SelectKBest(chi2, k=k)),
        ("dense", FunctionTransformer(en_dense)),
        ("clf", ebm),
    ])
