"""Etape DVC 'prepare' : nettoie, uniformise et decoupe les deux jeux.

Sorties (data/processed/, CSV UTF-8) :
- train.csv      MDMD 80 % (+ MYC moitie A si include_myc_traffic, version 2)
- test.csv       MDMD 20 %, test de reference
- myc_trafic.csv MYC moitie A : trafic simule en production, puis donnees de reentrainement
- myc_test.csv   MYC moitie B : test externe, jamais utilise pour entrainer
- myc_trafic.json  textes bruts du trafic, lus par Node-RED
"""
import json

import pandas as pd
from sklearn.model_selection import train_test_split

from src.config import DATA_PROC, DATA_RAW, REPORTS, params
from src.text_clean import ecriture, nettoyer

COLONNES = ["texte", "texte_propre", "label", "ecriture", "source"]


def charger_mdmd() -> pd.DataFrame:
    df = pd.read_csv(DATA_RAW / "MDMD.csv", sep=";", encoding="utf-8", on_bad_lines="skip")
    df = df[df["Lang-tag"].isin(["DAA", "DAL"])].dropna(subset=["comment", "SA-tag"])
    return pd.DataFrame({
        "texte": df["comment"].astype(str),
        "label": df["SA-tag"].astype(int).map({1: "positif", 2: "negatif", 3: "neutre"}),
        "ecriture": df["Lang-tag"].map({"DAA": "arabe", "DAL": "arabizi"}),
        "source": "mdmd",
    })


def charger_myc() -> pd.DataFrame:
    df = pd.read_csv(DATA_RAW / "MYC.csv", encoding="utf-16", sep=None, engine="python")
    df = df.dropna(subset=["sentence", "polarity"])
    textes = df["sentence"].astype(str)
    return pd.DataFrame({
        "texte": textes,
        "label": df["polarity"].astype(int).map({1: "positif", -1: "negatif"}),
        "ecriture": textes.map(ecriture),
        "source": "myc",
    })


def finaliser(df: pd.DataFrame) -> pd.DataFrame:
    df = df.dropna(subset=["label"]).copy()
    df["texte_propre"] = df["texte"].map(nettoyer)
    df = df[df["texte_propre"].str.len() > 0]
    return df.drop_duplicates(subset=["texte_propre", "label"])[COLONNES]


def main():
    p = params()["data"]
    DATA_PROC.mkdir(parents=True, exist_ok=True)

    mdmd = finaliser(charger_mdmd())
    train, test = train_test_split(mdmd, test_size=p["test_size"], stratify=mdmd["label"],
                                   random_state=p["seed"])

    myc = finaliser(charger_myc())
    trafic, myc_test = train_test_split(myc, test_size=0.5, stratify=myc["label"],
                                        random_state=p["seed"])

    if p["include_myc_traffic"]:  # version 2 : on apprend aussi sur le trafic annote
        train = pd.concat([train, trafic], ignore_index=True)

    for nom, df in [("train", train), ("test", test), ("myc_trafic", trafic), ("myc_test", myc_test)]:
        df.to_csv(DATA_PROC / f"{nom}.csv", index=False, encoding="utf-8")
    with open(DATA_PROC / "myc_trafic.json", "w", encoding="utf-8") as f:
        json.dump(trafic["texte"].tolist(), f, ensure_ascii=False)

    stats = {
        nom: {"lignes": len(df), "labels": df["label"].value_counts().to_dict(),
              "ecriture": df["ecriture"].value_counts().to_dict(),
              "mots_moyens": round(df["texte"].str.split().str.len().mean(), 1)}
        for nom, df in [("train", train), ("test", test), ("myc_trafic", trafic), ("myc_test", myc_test)]
    }
    REPORTS.mkdir(exist_ok=True)
    with open(REPORTS / "data_stats.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    for nom, s in stats.items():
        print(f"{nom:11s} {s['lignes']:6d} lignes  {s['labels']}  {s['ecriture']}")


if __name__ == "__main__":
    main()
