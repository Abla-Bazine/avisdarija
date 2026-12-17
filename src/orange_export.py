"""Etape DVC 'orange' : fichier pret pour l'exploration sans code dans Orange (TP 5 et 8).

Orange travaille sur un tableau. On transforme donc chaque avis en colonnes lisibles :
longueur, ecriture, chiffres de l'arabizi, ponctuation, et presence des 40 mots les plus
lies au sentiment (chi2).
Le texte brut des avis n'est PAS copie : ce tableau est montre a l'ecran (Data Table), et les
commentaires Facebook de MDMD contiennent souvent des insultes qu'aucun filtre n'attrape toutes.
Les avis grossiers sont aussi ecartes avant le choix des 40 mots, pour que ces colonnes restent propres.
Format .tab d'Orange : 3 lignes d'en-tete (noms, types, roles) -> la cible est deja reglee.
"""
import re

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.feature_selection import chi2

from src.config import DATA_PROC, RACINE, params
from src.text_clean import nettoyer
from src.vulgarite import est_suspect

N_AVIS, N_MOTS = 6000, 40
_EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")


def main():
    P = params()
    df = pd.read_csv(DATA_PROC / "train.csv", keep_default_na=False)
    # Le tableau est montre a l'ecran (Data Table) : on ecarte les avis grossiers ou insultants.
    # Le modele, lui, reste entraine sur toutes les donnees (etape train).
    df = df[~df["texte"].map(est_suspect)]
    df = df[df["source"] == "mdmd"].groupby("label").sample(n=N_AVIS // 3, random_state=P["data"]["seed"])
    propre = df["texte"].map(nettoyer)

    vec = CountVectorizer(binary=True, min_df=20, token_pattern=r"(?u)\b\w\w+\b")
    X = vec.fit_transform(propre)
    score, _ = chi2(X, df["label"])
    meilleurs = np.argsort(np.nan_to_num(score))[::-1][:N_MOTS]
    mots = vec.get_feature_names_out()[meilleurs]

    t = pd.DataFrame({
        "sentiment": df["label"].to_numpy(),
        "ecriture": df["ecriture"].to_numpy(),
        "n_mots": df["texte"].str.split().str.len().to_numpy(),
        "n_caracteres": df["texte"].str.len().to_numpy(),
        "n_chiffres_arabizi": df["texte"].str.count(r"[2-9]").to_numpy(),
        "n_exclamations": df["texte"].str.count("!").to_numpy(),
        "n_emojis": df["texte"].map(lambda s: len(_EMOJI.findall(s))).to_numpy(),
    })
    for j, m in zip(meilleurs, mots):
        t[f"mot_{m}"] = X[:, j].toarray().ravel()
    types = ["d", "d"] + ["c"] * 5 + ["d"] * len(mots)
    roles = ["class", ""] + [""] * 5 + [""] * len(mots)
    sortie = RACINE / "orange" / "avis_orange.tab"
    sortie.parent.mkdir(exist_ok=True)
    with open(sortie, "w", encoding="utf-8", newline="") as f:
        f.write("\t".join(t.columns) + "\n" + "\t".join(types) + "\n" + "\t".join(roles) + "\n")
        t.to_csv(f, sep="\t", header=False, index=False)
    print(f"{sortie.name} : {len(t)} avis, {t.shape[1] - 1} colonnes ; mots : {', '.join(mots[:12])} ...")


if __name__ == "__main__":
    main()
