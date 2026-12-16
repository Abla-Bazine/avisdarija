"""Securite de l'API (TP 10) : cle d'API, limite de debit, erreurs discretes.

- Cle d'API : en-tete X-API-Key, comparee en temps constant ; les cles viennent de
  l'environnement (fichier .env en local, Secret Kubernetes en production), jamais du code.
- Limite de debit : N requetes par minute et par cle (fenetre glissante en memoire).
  En production a plusieurs replicas, cette limite se tient dans une passerelle ou dans Redis.
"""
import os
import secrets
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

_entete = APIKeyHeader(name="X-API-Key", auto_error=False)


def cles_autorisees() -> list[str]:
    return [c.strip() for c in os.getenv("API_KEYS", "").split(",") if c.strip()]


class LimiteDebit:
    def __init__(self, par_minute: int):
        self.par_minute = par_minute
        self.appels: dict[str, deque] = defaultdict(deque)

    def verifier(self, cle: str):
        maintenant = time.monotonic()
        fenetre = self.appels[cle]
        while fenetre and maintenant - fenetre[0] > 60:
            fenetre.popleft()
        if len(fenetre) >= self.par_minute:
            attente = int(60 - (maintenant - fenetre[0])) + 1
            raise HTTPException(429, "Trop de requetes, reessayez plus tard.",
                                headers={"Retry-After": str(attente)})
        fenetre.append(maintenant)


limite = LimiteDebit(int(os.getenv("RATE_LIMIT_PER_MIN", "120")))


def verifier_cle(cle: str | None = Security(_entete)) -> str:
    autorisees = cles_autorisees()
    if not cle or not any(secrets.compare_digest(cle, a) for a in autorisees):
        raise HTTPException(401, "Cle d'API absente ou invalide.")
    limite.verifier(cle)
    return cle
