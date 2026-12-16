"""Flux Prefect de reentrainement (TP 7).

Taches : choisir les donnees -> dvc repro (prepare, train, evaluate, explain, fairness)
-> controle qualite -> promotion. Si la promotion est refusee, le flux echoue (rouge dans
l'interface Prefect) : la production reste sur l'ancienne version.

Lancer une fois :           python flows/retrain_flow.py
Deploiement planifie :      python flows/retrain_flow.py serve
  (lundi 3 h, et declenchable par Node-RED via l'API de Prefect quand une derive est detectee)
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from prefect import flow, get_run_logger, task

RACINE = Path(__file__).resolve().parent.parent
NOM_FLUX, NOM_DEPLOIEMENT = "reentrainement-avis-darija", "derive-ou-hebdomadaire"


def commande(*args: str) -> str:
    """Execute une commande dans le dossier du projet et renvoie la fin de sa sortie."""
    r = subprocess.run(list(args), cwd=RACINE, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"{' '.join(args)} a echoue :\n{r.stderr[-2000:]}")
    return r.stdout[-1500:]


@task(name="choisir les donnees")
def choisir_donnees(inclure_trafic: bool) -> str:
    """Version 2 = MDMD + trafic MYC annote. On modifie seulement la ligne concernee."""
    chemin = RACINE / "params.yaml"
    texte = chemin.read_text(encoding="utf-8")
    valeur = "true" if inclure_trafic else "false"
    chemin.write_text(re.sub(r"include_myc_traffic: \w+", f"include_myc_traffic: {valeur}", texte),
                      encoding="utf-8")
    return "MDMD + trafic MYC" if inclure_trafic else "MDMD seul"


@task(name="pipeline DVC")
def pipeline_dvc() -> str:
    dvc = shutil.which("dvc") or str(Path(sys.executable).parent / "dvc.exe")
    return commande(dvc, "repro")


@task(name="controle qualite")
def controle_qualite() -> dict:
    m = json.loads((RACINE / "reports" / "metrics.json").read_text(encoding="utf-8"))
    eq = json.loads((RACINE / "reports" / "fairness.json").read_text(encoding="utf-8"))
    return {"mdmd_macro_f1": m["mdmd_macro_f1"], "myc_exactitude": m["myc_exactitude"],
            "myc_part_neutre": m["myc_part_neutre"], "ecart_ecriture": eq["mdmd_ecart_macro_f1"]}


@task(name="promotion")
def promotion() -> dict:
    commande(sys.executable, "-m", "src.promote")
    return json.loads((RACINE / "reports" / "promotion.json").read_text(encoding="utf-8"))


@flow(name=NOM_FLUX, log_prints=True)
def reentrainement(inclure_trafic: bool = True) -> dict:
    log = get_run_logger()
    log.info("Donnees : %s", choisir_donnees(inclure_trafic))
    pipeline_dvc()
    scores = controle_qualite()
    log.info("Scores du candidat : %s", scores)
    decision = promotion()
    if not decision["promu"]:
        raise ValueError(f"Promotion refusee : {decision['raisons']}")
    if decision.get("inchange"):
        log.info("Donnees et parametres inchanges : la version %s reste en production", decision["version"])
        return {**scores, **decision}
    log.info("Version %s en production (remplace %s)", decision["version"], decision.get("remplace"))
    return {**scores, **decision}


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "serve":
        reentrainement.serve(name=NOM_DEPLOIEMENT, cron="0 3 * * 1", parameters={"inclure_trafic": True})
    else:
        reentrainement()
