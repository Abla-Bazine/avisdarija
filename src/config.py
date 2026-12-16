"""Chemins et reglages partages par toutes les etapes du pipeline."""
import os
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parent.parent
DATA_RAW = RACINE / "data" / "raw"
DATA_PROC = RACINE / "data" / "processed"
REPORTS = RACINE / "reports"
FIGURES = REPORTS / "figures"
MODELE_API = RACINE / "api" / "model"

# Les trois classes, dans un ordre fixe : l'indice sert d'etiquette numerique.
CLASSES = ["negatif", "neutre", "positif"]

# MLflow : base SQLite locale (pas de serveur obligatoire pour le pipeline).
TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", f"sqlite:///{(RACINE / 'mlflow.db').as_posix()}")
ARTEFACTS = (RACINE / "mlartifacts").as_uri()
EXPERIENCE = "avis-darija"
NOM_MODELE = "avis-darija"


def params() -> dict:
    """Lit params.yaml (source unique des reglages, suivie par DVC)."""
    with open(RACINE / "params.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def init_mlflow():
    """Pointe MLflow sur la base du projet et cree l'experience si besoin."""
    import mlflow

    mlflow.set_tracking_uri(TRACKING_URI)
    if mlflow.get_experiment_by_name(EXPERIENCE) is None:
        mlflow.create_experiment(EXPERIENCE, artifact_location=ARTEFACTS)
    mlflow.set_experiment(EXPERIENCE)
    return mlflow
