"""Etat de l'API, affiche dans l'en-tete de chaque page (garde 15 s pour ne pas l'appeler a chaque clic)."""
import time

import requests
from django.conf import settings

_cache = {"quand": 0.0, "etat": None}


def etat_api(request):
    if time.monotonic() - _cache["quand"] > 15:
        try:
            r = requests.get(f"{settings.API_URL}/health", timeout=0.6)
            etat = {"ok": r.ok, "version": r.json().get("version_modele") if r.ok else None}
        except (requests.RequestException, ValueError):
            etat = {"ok": False, "version": None}
        _cache.update(quand=time.monotonic(), etat=etat)
    return {"api": _cache["etat"]}
