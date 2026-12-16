"""Etape DVC 'train' : FLAML (AutoML) contre EBM (modele interpretable), suivis dans MLflow.

- Une execution parente 'entrainement', une execution enfant par candidat.
- Les deux candidats sont compares sur une validation (10 % du train) ; le test reste
  reserve a l'etape evaluate.
- Seul le champion est enregistre comme modele (economie de disque) et ajoute au registre.
Sortie : reports/train.json (run du champion, version du registre, scores de validation).
"""
import json
import time

import matplotlib
import numpy as np
import pandas as pd
from flaml import AutoML
from interpret.glassbox import ExplainableBoostingClassifier
from mlflow.models import infer_signature
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split

from src.config import CLASSES, DATA_PROC, FIGURES, NOM_MODELE, REPORTS, init_mlflow, params
from src.modeles import pipeline_ebm, pipeline_texte, vectoriseur

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def entrainer_flaml(P, Xfit, yfit):
    """FLAML cherche le meilleur modele sur les n-grammes ; on garde l'estimateur sklearn final."""
    vec = vectoriseur(P["features"]).fit(Xfit)
    automl = AutoML()
    automl.fit(vec.transform(Xfit), yfit, task="classification", metric=P["automl"]["metric"],
               time_budget=P["automl"]["time_budget"], estimator_list=P["automl"]["estimators"],
               seed=P["data"]["seed"], verbose=0, log_file_name=str(REPORTS / "flaml.log"),
               mlflow_logging=False)  # on journalise nous-memes, sans les 100 essais de FLAML
    pipe = pipeline_texte(P["features"], automl.model.estimator)
    pipe.set_params(tfidf=vec)  # vectoriseur deja ajuste : le pipeline est pret sans refit
    infos = {"modele": automl.best_estimator, "config": automl.best_config,
             "essais": len(automl.config_history)}
    return pipe, infos


def entrainer_ebm(P, Xfit, yfit):
    e = P["ebm"]
    ebm = ExplainableBoostingClassifier(interactions=0, outer_bags=e["outer_bags"],
                                        max_rounds=e["max_rounds"], random_state=P["data"]["seed"],
                                        n_jobs=-2)
    pipe = pipeline_ebm(P["features"], e["k_features"], ebm).fit(Xfit, yfit)
    return pipe, {"modele": "ebm", "k_features": e["k_features"]}


def figure_ebm(pipe, chemin):
    """Les 15 n-grammes qui pesent le plus dans l'EBM : le modele se lit directement."""
    noms = pipe.named_steps["tfidf"].get_feature_names_out()[pipe.named_steps["selection"].get_support()]
    imp = pipe.named_steps["clf"].term_importances()
    ordre = np.argsort(imp)[-15:]
    plt.figure(figsize=(7, 5))
    plt.barh([repr(noms[i]) for i in ordre], imp[ordre], color="#4C78A8")
    plt.title("EBM : n-grammes les plus importants")
    plt.xlabel("importance moyenne")
    plt.tight_layout()
    plt.savefig(chemin, dpi=110)
    plt.close()


def main():
    P = params()
    mlflow = init_mlflow()
    train = pd.read_csv(DATA_PROC / "train.csv", keep_default_na=False)
    X, y = train["texte"].tolist(), train["label"].map(CLASSES.index).to_numpy()
    Xfit, Xval, yfit, yval = train_test_split(X, y, test_size=0.1, stratify=y, random_state=P["data"]["seed"])
    version_donnees = "v2 (MDMD + trafic MYC)" if P["data"]["include_myc_traffic"] else "v1 (MDMD)"

    resultats = {}
    with mlflow.start_run(run_name=f"entrainement {version_donnees}") as parent:
        mlflow.log_params({"donnees": version_donnees, "lignes_train": len(X),
                           **{f"features.{k}": v for k, v in P["features"].items()}})
        for nom, fonction in [("flaml", entrainer_flaml), ("ebm", entrainer_ebm)]:
            with mlflow.start_run(run_name=nom, nested=True) as run:
                t0 = time.time()
                pipe, infos = fonction(P, Xfit, yfit)
                duree = time.time() - t0
                f1 = f1_score(yval, pipe.predict(Xval), average="macro")
                mlflow.log_params({k: str(v)[:250] for k, v in infos.items()})
                mlflow.log_metrics({"val_macro_f1": f1, "duree_entrainement_s": duree})
                if nom == "ebm":
                    figure_ebm(pipe, FIGURES / "ebm_importances.png")
                    mlflow.log_artifact(str(FIGURES / "ebm_importances.png"))
                print(f"{nom:5s} macro-F1 validation = {f1:.4f}  ({duree:.0f} s)  {infos['modele']}")
                resultats[nom] = {"pipe": pipe, "f1": f1, "run_id": run.info.run_id, "infos": infos}

        champion = max(resultats, key=lambda n: resultats[n]["f1"])
        c = resultats[champion]
        exemple = pd.DataFrame({"texte": ["khdma mzyana bzaf", "ما عجبنيش هاد الخدمة"]})
        with mlflow.start_run(run_id=c["run_id"], nested=True):
            # Format pickle : le pipeline contient nos fonctions de nettoyage (src.*), que le
            # format skops refuse par defaut. Le fichier n'est produit que par ce pipeline.
            info = mlflow.sklearn.log_model(
                c["pipe"], name="model", input_example=exemple,
                serialization_format=mlflow.sklearn.SERIALIZATION_FORMAT_PICKLE,
                signature=infer_signature(exemple, c["pipe"].predict(exemple)))
            mlflow.set_tag("champion", "oui")
        version = mlflow.register_model(info.model_uri, NOM_MODELE)
        mlflow.log_metric("champion_val_macro_f1", c["f1"])
        mlflow.set_tag("champion", champion)

    sortie = {"champion": champion, "run_id": c["run_id"], "parent_run_id": parent.info.run_id,
              "model_uri": info.model_uri, "version_registre": int(version.version),
              "donnees": version_donnees,
              "val_macro_f1": {n: round(r["f1"], 4) for n, r in resultats.items()},
              "flaml": {k: str(v) for k, v in resultats["flaml"]["infos"].items()}}
    with open(REPORTS / "train.json", "w", encoding="utf-8") as f:
        json.dump(sortie, f, ensure_ascii=False, indent=2)
    print(f"champion : {champion} -> {NOM_MODELE} version {version.version}")


if __name__ == "__main__":
    main()
