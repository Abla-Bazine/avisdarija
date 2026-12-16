"""Etape DVC 'explain' : explications SHAP au niveau des mots.

SHAP (explainer de partition + masqueur de texte) retire des groupes de mots et mesure
l'effet sur la probabilite de chaque classe. On en tire :
- une vue globale : les mots qui poussent le plus vers positif et vers negatif ;
- deux explications locales (un avis en arabizi, un en ecriture arabe), en image et en HTML.
Toutes les sorties sont aussi envoyees dans MLflow, dans l'execution du champion.
"""
from collections import defaultdict

import numpy as np
import pandas as pd
import shap

from src.config import CLASSES, DATA_PROC, FIGURES, params
from src.outils import charger_champion, ecrire_json, lisible, plt

COULEURS = {"positif": "#2E7D32", "negatif": "#C62828"}


def figure_barres(paires, titre, couleur, chemin):
    mots = [lisible(m) for m, _ in paires][::-1]
    valeurs = [v for _, v in paires][::-1]
    plt.figure(figsize=(7, 5))
    plt.barh(mots, valeurs, color=couleur)
    plt.title(titre)
    plt.xlabel("contribution SHAP moyenne a la probabilite")
    plt.tight_layout()
    plt.savefig(chemin, dpi=110)
    plt.close()


def main():
    P = params()
    mlflow, infos, pipe = charger_champion()
    test = pd.read_csv(DATA_PROC / "test.csv", keep_default_na=False)
    test = test[test["texte"].str.split().str.len().between(2, 40)]
    echantillon = test.groupby("label").sample(n=P["explain"]["n_examples"] // 3,
                                               random_state=P["data"]["seed"])

    explainer = shap.Explainer(lambda textes: pipe.predict_proba(list(textes)),
                               shap.maskers.Text(r"\W+"), output_names=CLASSES)
    valeurs = explainer(echantillon["texte"].tolist(), batch_size=64, silent=True)

    # Vue globale : contribution moyenne de chaque mot (vu au moins 3 fois) par classe.
    globale = {}
    for classe in ("positif", "negatif"):
        k = CLASSES.index(classe)
        contributions = defaultdict(list)
        for i in range(len(echantillon)):
            for mot, v in zip(valeurs[i].data, valeurs[i].values[:, k]):
                mot = mot.strip().lower()
                if len(mot) > 1:
                    contributions[mot].append(v)
        moyennes = {m: float(np.mean(v)) for m, v in contributions.items() if len(v) >= 3}
        top = sorted(moyennes.items(), key=lambda x: x[1], reverse=True)[:15]
        globale[classe] = [(m, round(v, 4)) for m, v in top]
        figure_barres(top, f"Mots qui poussent vers « {classe} » (SHAP, {len(echantillon)} avis)",
                      COULEURS[classe], FIGURES / f"shap_global_{classe}.png")

    # Explications locales : un avis par ecriture, choisi parmi les predictions les plus sures.
    proba = pipe.predict_proba(echantillon["texte"].tolist())
    locales = {}
    for ecr in ("arabizi", "arabe"):
        idx = np.where((echantillon["ecriture"].to_numpy() == ecr) & (proba.argmax(1) != 1))[0]
        i = idx[np.argmax(proba[idx].max(1))]
        k = int(proba[i].argmax())
        sv = valeurs[i, :, k]
        paires = sorted(zip(sv.data, sv.values), key=lambda x: abs(x[1]), reverse=True)[:10]
        paires = [(m.strip(), float(v)) for m, v in paires if m.strip()]
        locales[ecr] = {"texte": echantillon["texte"].iloc[i], "prediction": CLASSES[k],
                        "mots": [(m, round(v, 4)) for m, v in paires]}
        plt.figure(figsize=(7, 4))
        plt.barh([lisible(m) for m, _ in paires][::-1], [v for _, v in paires][::-1],
                 color=["#4C78A8" if v > 0 else "#B0B0B0" for _, v in paires][::-1])
        plt.title(f"Pourquoi « {CLASSES[k]} » ? (avis en {ecr})")
        plt.xlabel(f"contribution a P({CLASSES[k]}) : bleu = pousse vers, gris = pousse contre")
        plt.tight_layout()
        plt.savefig(FIGURES / f"shap_local_{ecr}.png", dpi=110)
        plt.close()
        with open(FIGURES / f"shap_local_{ecr}.html", "w", encoding="utf-8") as f:
            f.write(shap.plots.text(valeurs[i], display=False))

    ecrire_json("shap.json", {"globale": globale, "locales": locales})
    with mlflow.start_run(run_id=infos["run_id"]):
        for f in FIGURES.glob("shap_*"):
            mlflow.log_artifact(str(f), artifact_path="shap")
    for classe, top in globale.items():
        print(classe, ":", ", ".join(m for m, _ in top[:8]))


if __name__ == "__main__":
    main()
