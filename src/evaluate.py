"""Etape DVC 'evaluate' : mesure le champion sur le test MDMD et sur le test externe MYC.

- MDMD (3 classes) : macro-F1, exactitude, F1 par classe, matrice de confusion.
- MYC (2 classes) : on compare seulement positif et negatif ; on mesure aussi la part
  d'avis que le modele classe 'neutre', signe qu'il ne reconnait pas ce style de texte.
- Valeurs de reference pour la surveillance (confiance moyenne, longueur des textes) :
  Node-RED les compare au trafic reel pour detecter une derive.
"""
import numpy as np
import pandas as pd
from sklearn.metrics import ConfusionMatrixDisplay, accuracy_score, f1_score

from src.config import CLASSES, DATA_PROC, FIGURES, params
from src.outils import charger_champion, ecrire_json, plt


def main():
    mlflow, infos, pipe = charger_champion()
    test = pd.read_csv(DATA_PROC / "test.csv", keep_default_na=False)
    myc = pd.read_csv(DATA_PROC / "myc_test.csv", keep_default_na=False)

    y = test["label"].map(CLASSES.index).to_numpy()
    proba = pipe.predict_proba(test["texte"].tolist())
    pred = proba.argmax(1)
    f1_classes = f1_score(y, pred, average=None)

    proba_m = pipe.predict_proba(myc["texte"].tolist())
    i_neg, i_neu, i_pos = (CLASSES.index(c) for c in ("negatif", "neutre", "positif"))
    pred_m = np.where(proba_m[:, i_pos] >= proba_m[:, i_neg], "positif", "negatif")

    metriques = {
        "mdmd_macro_f1": f1_score(y, pred, average="macro"),
        "mdmd_exactitude": accuracy_score(y, pred),
        **{f"mdmd_f1_{c}": v for c, v in zip(CLASSES, f1_classes)},
        "myc_exactitude": accuracy_score(myc["label"], pred_m),
        "myc_macro_f1": f1_score(myc["label"], pred_m, average="macro"),
        "myc_part_neutre": float((proba_m.argmax(1) == i_neu).mean()),
    }
    metriques = {k: round(float(v), 4) for k, v in metriques.items()}

    # Reference de surveillance = le trafic que le modele est cense connaitre. Version 1 : MDMD.
    # Si le modele a appris aussi le trafic MYC (version 2), on mesure sur les deux tests,
    # sinon le style MYC (textes longs) serait toujours vu comme une derive : boucle sans fin.
    avec_myc = params()["data"]["include_myc_traffic"]
    proba_ref = np.vstack([proba, proba_m]) if avec_myc else proba
    textes_ref = pd.concat([test["texte"], myc["texte"]]) if avec_myc else test["texte"]
    reference = {
        "donnees": "MDMD + MYC" if avec_myc else "MDMD",
        "mots_moyens": round(float(textes_ref.str.split().str.len().mean()), 2),
        "part_neutre": round(float((proba_ref.argmax(1) == i_neu).mean()), 4),
        "confiance_moyenne": round(float(proba_ref.max(1).mean()), 4),
        "confiance_moyenne_mdmd": round(float(proba.max(1).mean()), 4),
        "confiance_moyenne_myc": round(float(proba_m.max(1).mean()), 4),
        "mots_moyens_mdmd": round(float(test["texte"].str.split().str.len().mean()), 2),
        "mots_moyens_myc": round(float(myc["texte"].str.split().str.len().mean()), 2),
        "part_par_classe_mdmd": {c: round(float((pred == i).mean()), 4) for i, c in enumerate(CLASSES)},
    }

    fig, ax = plt.subplots(figsize=(5.5, 4.5))
    ConfusionMatrixDisplay.from_predictions(y, pred, display_labels=CLASSES, ax=ax, colorbar=False,
                                            cmap="Blues", values_format="d")
    ax.set_title(f"Test MDMD : macro-F1 {metriques['mdmd_macro_f1']:.3f}")
    fig.tight_layout()
    fig.savefig(FIGURES / "confusion_mdmd.png", dpi=110)
    plt.close(fig)

    with mlflow.start_run(run_id=infos["run_id"]):
        mlflow.log_metrics(metriques)
        mlflow.log_dict(reference, "reference_surveillance.json")
        mlflow.log_artifact(str(FIGURES / "confusion_mdmd.png"))
    ecrire_json("metrics.json", metriques)
    ecrire_json("reference.json", reference)
    for k, v in metriques.items():
        print(f"{k:18s} {v}")


if __name__ == "__main__":
    main()
