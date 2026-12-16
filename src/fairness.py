"""Etape DVC 'fairness' : le modele marche-t-il aussi bien en ecriture arabe qu'en arabizi ?

Fairlearn (MetricFrame) calcule chaque metrique par groupe d'ecriture. Un ecart trop grand
bloque la promotion (seuil fairness.max_gap dans params.yaml). On regarde aussi la part
d'avis classes 'negatif' par groupe : MYC compte 82 % de negatifs en ecriture arabe, et le
modele ne doit pas apprendre "ecriture arabe = client mecontent".
"""
from functools import partial

import numpy as np
import pandas as pd
from fairlearn.metrics import MetricFrame
from sklearn.metrics import accuracy_score, f1_score

from src.config import CLASSES, DATA_PROC, FIGURES, params
from src.outils import charger_champion, ecrire_json, plt


def part_negatif(y_true, y_pred):
    return float(np.mean(np.asarray(y_pred) == "negatif"))


def main():
    P = params()
    mlflow, infos, pipe = charger_champion()
    test = pd.read_csv(DATA_PROC / "test.csv", keep_default_na=False)
    myc = pd.read_csv(DATA_PROC / "myc_test.csv", keep_default_na=False)
    pred = np.array(CLASSES)[pipe.predict(test["texte"].tolist())]

    mf = MetricFrame(metrics={"macro_f1": partial(f1_score, average="macro"),
                              "exactitude": accuracy_score, "part_negatif": part_negatif},
                     y_true=test["label"], y_pred=pred, sensitive_features=test["ecriture"])

    proba_m = pipe.predict_proba(myc["texte"].tolist())
    pred_m = np.where(proba_m[:, CLASSES.index("positif")] >= proba_m[:, CLASSES.index("negatif")],
                      "positif", "negatif")
    mf_myc = MetricFrame(metrics={"exactitude": accuracy_score, "part_negatif": part_negatif},
                         y_true=myc["label"], y_pred=pred_m, sensitive_features=myc["ecriture"])

    ecart = float(mf.difference()["macro_f1"])
    resultat = {
        "mdmd_par_ecriture": mf.by_group.round(4).to_dict(orient="index"),
        "mdmd_ecart_macro_f1": round(ecart, 4),
        "myc_par_ecriture": mf_myc.by_group.round(4).to_dict(orient="index"),
        "myc_ecart_exactitude": round(float(mf_myc.difference()["exactitude"]), 4),
        "seuil": P["fairness"]["max_gap"],
        "equite_ok": bool(ecart <= P["fairness"]["max_gap"]),
    }

    groupes = list(mf.by_group.index)
    x = np.arange(len(groupes))
    plt.figure(figsize=(6, 4))
    plt.bar(x - 0.2, mf.by_group["macro_f1"], 0.4, label="MDMD macro-F1", color="#4C78A8")
    plt.bar(x + 0.2, [mf_myc.by_group["exactitude"].get(g, 0) for g in groupes], 0.4,
            label="MYC exactitude", color="#F58518")
    plt.xticks(x, groupes)
    plt.ylim(0, 1)
    plt.title(f"Qualite par ecriture (ecart MDMD : {ecart:.3f}, seuil {P['fairness']['max_gap']})")
    plt.legend()
    plt.tight_layout()
    plt.savefig(FIGURES / "equite_ecriture.png", dpi=110)
    plt.close()

    with mlflow.start_run(run_id=infos["run_id"]):
        mlflow.log_metrics({"equite_ecart_macro_f1": ecart,
                            "equite_ecart_myc": resultat["myc_ecart_exactitude"]})
        mlflow.log_artifact(str(FIGURES / "equite_ecriture.png"))
        mlflow.set_tag("equite_ok", str(resultat["equite_ok"]))
    ecrire_json("fairness.json", resultat)
    print(mf.by_group.round(3).to_string())
    print(mf_myc.by_group.round(3).to_string())
    print("ecart macro-F1 :", round(ecart, 4), "-> equite_ok =", resultat["equite_ok"])


if __name__ == "__main__":
    main()
