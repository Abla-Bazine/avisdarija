"""Petites fonctions communes aux etapes evaluate, explain, fairness et promote."""
import json

import matplotlib

matplotlib.use("Agg")
import arabic_reshaper  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from bidi.algorithm import get_display  # noqa: E402

from src.config import REPORTS  # noqa: E402

# Polices Windows qui contiennent les lettres arabes ; matplotlib prend la premiere trouvee.
plt.rcParams["font.family"] = ["Segoe UI", "Arial", "DejaVu Sans"]


def lisible(mot: str) -> str:
    """Rend un mot arabe lisible dans un graphique (lettres liees, lecture de droite a gauche)."""
    return get_display(arabic_reshaper.reshape(mot))


def lire_json(nom: str) -> dict:
    with open(REPORTS / nom, encoding="utf-8") as f:
        return json.load(f)


def ecrire_json(nom: str, contenu: dict):
    with open(REPORTS / nom, "w", encoding="utf-8") as f:
        json.dump(contenu, f, ensure_ascii=False, indent=2)


def charger_champion():
    """Recharge depuis MLflow le pipeline du champion de la derniere etape train."""
    from src.config import init_mlflow

    mlflow = init_mlflow()
    infos = lire_json("train.json")
    return mlflow, infos, mlflow.sklearn.load_model(infos["model_uri"])
