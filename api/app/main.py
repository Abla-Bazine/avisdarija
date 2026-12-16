"""API AvisDarija : sentiment d'un avis client en darija (ecriture arabe ou arabizi).

Routes
- GET  /health        etat du service et version du modele (sans cle, pour Kubernetes)
- GET  /v1/modele     version, metriques et valeurs de reference du modele en service
- POST /v1/predict    {"texte": "..."} -> sentiment, confiance, probabilites, id_requete
- POST /v1/explain    idem + les mots qui ont le plus pese dans la decision

Le modele (pipeline complet : nettoyage + n-grammes + classifieur) est charge une seule
fois au demarrage depuis MODEL_DIR (api/model/ en local, /app/model dans l'image).
"""
import json
import logging
import os
import re
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import joblib
import numpy as np
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from src.text_clean import ecriture

from .security import verifier_cle

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
MODEL_DIR = Path(os.getenv("MODEL_DIR", Path(__file__).resolve().parent.parent / "model"))
MAX_CARACTERES = int(os.getenv("MAX_CHARS", "1000"))

journal = logging.getLogger("avisdarija")
logging.basicConfig(level=logging.INFO, format="%(message)s")
ETAT: dict = {}


def charger_modele():
    """Charge le pipeline et ses metadonnees. promote.py ecrit model.joblib puis meta.json :
    un changement de meta.json signale donc un nouveau modele complet."""
    ETAT["modele"] = joblib.load(MODEL_DIR / "model.joblib")
    ETAT["meta"] = json.loads((MODEL_DIR / "meta.json").read_text(encoding="utf-8"))
    ETAT["date_meta"] = (MODEL_DIR / "meta.json").stat().st_mtime
    journal.info(json.dumps({"evenement": "modele_charge", "version": ETAT["meta"]["version"]}))


def verifier_mise_a_jour():
    """En local, une nouvelle promotion est prise en compte sans redemarrer l'API.
    Dans Kubernetes, le modele est dans l'image : la mise a jour passe par un rollout."""
    if (MODEL_DIR / "meta.json").stat().st_mtime != ETAT["date_meta"]:
        charger_modele()


@asynccontextmanager
async def cycle_de_vie(app: FastAPI):
    charger_modele()
    yield
    ETAT.clear()


app = FastAPI(title="AvisDarija", version="1.0", lifespan=cycle_de_vie,
              description="Analyse de sentiment des avis clients en darija.")
app.add_middleware(CORSMiddleware,
                   allow_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()],
                   allow_methods=["GET", "POST"], allow_headers=["X-API-Key", "Content-Type"])


class Avis(BaseModel):
    texte: str = Field(..., min_length=1, max_length=MAX_CARACTERES,
                       examples=["khdma mzyana, tbarklah 3likom"])

    @field_validator("texte")
    @classmethod
    def pas_vide(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("le texte est vide")
        return v.strip()


class MotPoids(BaseModel):
    mot: str
    poids: float


class Prediction(BaseModel):
    id_requete: str
    sentiment: str
    confiance: float
    probabilites: dict[str, float]
    ecriture: str
    n_mots: int
    version_modele: int
    duree_ms: float


class Explication(Prediction):
    mots: list[MotPoids]


def predire(texte: str):
    verifier_mise_a_jour()
    proba = ETAT["modele"].predict_proba([texte])[0]
    classes = ETAT["meta"]["classes"]
    k = int(np.argmax(proba))
    return k, proba, {c: round(float(p), 4) for c, p in zip(classes, proba)}


def reponse(texte: str, debut: float, k, proba, probas) -> dict:
    return {"id_requete": uuid.uuid4().hex[:12], "sentiment": ETAT["meta"]["classes"][k],
            "confiance": round(float(proba[k]), 4), "probabilites": probas,
            "ecriture": ecriture(texte), "n_mots": len(texte.split()),
            "version_modele": ETAT["meta"]["version"],
            "duree_ms": round((time.perf_counter() - debut) * 1000, 1)}


def tracer(route: str, r: dict):
    """Journal JSON d'une requete : jamais le texte du client, seulement des mesures."""
    journal.info(json.dumps({"route": route, **{k: r[k] for k in (
        "id_requete", "sentiment", "confiance", "ecriture", "n_mots", "version_modele", "duree_ms")}}))


@app.get("/health")
def sante():
    verifier_mise_a_jour()
    return {"statut": "ok", "version_modele": ETAT["meta"]["version"]}


@app.get("/v1/modele", dependencies=[Depends(verifier_cle)])
def modele():
    verifier_mise_a_jour()
    m = ETAT["meta"]
    return {k: m[k] for k in ("nom", "version", "donnees", "exporte_le", "metriques", "reference")}


@app.post("/v1/predict", response_model=Prediction, dependencies=[Depends(verifier_cle)])
def predict(avis: Avis):
    debut = time.perf_counter()
    r = reponse(avis.texte, debut, *predire(avis.texte))
    tracer("predict", r)
    return r


@app.post("/v1/explain", response_model=Explication, dependencies=[Depends(verifier_cle)])
def explain(avis: Avis):
    """Importance par retrait : on enleve chaque mot et on mesure la baisse de probabilite
    de la classe predite. Meme idee que SHAP (etape explain du pipeline), en plus rapide."""
    debut = time.perf_counter()
    k, proba, probas = predire(avis.texte)
    mots = re.findall(r"\w+", avis.texte)[:60]          # mots sans ponctuation (\w couvre l'arabe)
    variantes = [" ".join(mots[:i] + mots[i + 1:]) or " " for i in range(len(mots))]
    sans = ETAT["modele"].predict_proba(variantes)[:, k] if variantes else []
    poids = sorted(({"mot": m, "poids": round(float(proba[k] - p), 4)} for m, p in zip(mots, sans)),
                   key=lambda x: abs(x["poids"]), reverse=True)[:10]
    r = reponse(avis.texte, debut, k, proba, probas)
    tracer("explain", r)
    return {**r, "mots": poids}


@app.exception_handler(Exception)
async def erreur_interne(request: Request, exc: Exception):
    """Erreur discrete : aucun detail technique ne sort de l'API (il reste dans le journal)."""
    ref = uuid.uuid4().hex[:12]
    journal.error(json.dumps({"evenement": "erreur", "ref": ref, "type": type(exc).__name__}))
    return JSONResponse(status_code=500, content={"detail": "Erreur interne.", "ref": ref})
