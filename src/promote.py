"""Promotion du champion dans le registre MLflow, apres trois controles.

1. Qualite : macro-F1 sur le test MDMD >= promotion.min_macro_f1.
2. Equite : ecart de macro-F1 entre ecriture arabe et arabizi <= fairness.max_gap.
3. S'il existe deja une version @production : le candidat doit faire mieux sur le test
   externe MYC sans perdre plus de 0,02 de macro-F1 sur MDMD.

Promu : alias @production (l'ancienne passe en @precedente), modele exporte dans api/model/.
Refuse : alias @challenger, la production ne change pas.
Retour arriere : python -m src.promote --rollback  (remet @precedente en production).
Export seul    : python -m src.promote --exporter [VERSION]  (pour construire une image Docker).
"""
import argparse
import json
import sys
from datetime import datetime, timezone

import joblib
from mlflow import MlflowClient

from src.config import MODELE_API, NOM_MODELE, init_mlflow, params
from src.outils import ecrire_json, lire_json

TOLERANCE_MDMD = 0.02


def version_alias(client, alias):
    try:
        return client.get_model_version_by_alias(NOM_MODELE, alias)
    except Exception:
        return None


def exporter(mlflow, client, version: str):
    """Copie le pipeline de la version donnee dans api/model/ (charge par l'API et l'image Docker)."""
    v = client.get_model_version(NOM_MODELE, version)
    pipe = mlflow.sklearn.load_model(f"models:/{NOM_MODELE}/{version}")
    MODELE_API.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipe, MODELE_API / "model.joblib", compress=3)
    chemin = client.download_artifacts(v.run_id, "reference_surveillance.json")
    with open(chemin, encoding="utf-8") as f:
        reference = json.load(f)
    meta = {"nom": NOM_MODELE, "version": int(version), "donnees": v.tags.get("donnees", ""),
            "exporte_le": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "classes": ["negatif", "neutre", "positif"],
            "metriques": {k: float(x) for k, x in v.tags.items() if k.startswith(("mdmd_", "myc_"))},
            "reference": reference}
    with open(MODELE_API / "meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(f"api/model/ <- {NOM_MODELE} version {version}")


def retour_arriere(mlflow, client):
    prec, prod = version_alias(client, "precedente"), version_alias(client, "production")
    if prec is None:
        sys.exit("Aucune version @precedente : retour arriere impossible.")
    client.set_registered_model_alias(NOM_MODELE, "production", prec.version)
    if prod is not None:
        client.set_registered_model_alias(NOM_MODELE, "precedente", prod.version)
    exporter(mlflow, client, prec.version)
    print(f"Retour arriere : production = version {prec.version}")


def promouvoir(mlflow, client) -> dict:
    P = params()
    infos, m, eq = lire_json("train.json"), lire_json("metrics.json"), lire_json("fairness.json")
    v = str(infos["version_registre"])
    for k, x in {**m, "equite_ecart": eq["mdmd_ecart_macro_f1"], "donnees": infos["donnees"]}.items():
        client.set_model_version_tag(NOM_MODELE, v, k, str(x))

    raisons = []
    if m["mdmd_macro_f1"] < P["promotion"]["min_macro_f1"]:
        raisons.append(f"macro-F1 MDMD {m['mdmd_macro_f1']} < {P['promotion']['min_macro_f1']}")
    if not eq["equite_ok"]:
        raisons.append(f"ecart d'ecriture {eq['mdmd_ecart_macro_f1']} > {eq['seuil']}")
    prod = version_alias(client, "production")
    if prod is not None and str(prod.version) == v:          # rien de nouveau (dvc repro sans changement)
        decision = {"version": int(v), "promu": True, "inchange": True, "remplace": None}
        print(f"Version {v} deja en production : rien a faire")
        ecrire_json("promotion.json", decision)
        return decision
    if prod is not None:
        myc_prod, mdmd_prod = float(prod.tags["myc_exactitude"]), float(prod.tags["mdmd_macro_f1"])
        if m["myc_exactitude"] <= myc_prod:
            raisons.append(f"MYC {m['myc_exactitude']} <= production {myc_prod}")
        if m["mdmd_macro_f1"] < mdmd_prod - TOLERANCE_MDMD:
            raisons.append(f"MDMD {m['mdmd_macro_f1']} < production {mdmd_prod} - {TOLERANCE_MDMD}")

    if raisons:
        client.set_registered_model_alias(NOM_MODELE, "challenger", v)
        decision = {"version": int(v), "promu": False, "raisons": raisons}
        print(f"Version {v} refusee : " + " ; ".join(raisons))
    else:
        if prod is not None:
            client.set_registered_model_alias(NOM_MODELE, "precedente", prod.version)
        client.set_registered_model_alias(NOM_MODELE, "production", v)
        exporter(mlflow, client, v)
        decision = {"version": int(v), "promu": True,
                    "remplace": int(prod.version) if prod is not None else None}
        print(f"Version {v} promue en production")
    ecrire_json("promotion.json", decision)
    return decision


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rollback", action="store_true", help="remet la version @precedente en production")
    parser.add_argument("--exporter", nargs="?", const="production", metavar="VERSION",
                        help="re-exporte une version vers api/model/ (defaut : @production)")
    args = parser.parse_args()
    mlflow = init_mlflow()
    client = MlflowClient()
    if args.rollback:
        retour_arriere(mlflow, client)
    elif args.exporter:
        v = version_alias(client, "production").version if args.exporter == "production" else args.exporter
        exporter(mlflow, client, str(v))
    else:
        promouvoir(mlflow, client)


if __name__ == "__main__":
    main()
