import requests
from django.conf import settings
from django.db.models import Count
from django.shortcuts import render

from .forms import AvisForm
from .models import Analyse


def appeler_api(texte: str) -> tuple[dict | None, str | None]:
    """Appelle /v1/explain. Renvoie (resultat, None) ou (None, message d'erreur pour l'utilisateur)."""
    try:
        r = requests.post(f"{settings.API_URL}/v1/explain", json={"texte": texte},
                          headers={"X-API-Key": settings.API_KEY}, timeout=settings.API_TIMEOUT)
    except requests.RequestException:
        return None, "Le service d'analyse est indisponible. Réessayez dans un instant."
    if r.status_code == 401:
        return None, "Le site n'est pas autorisé à appeler l'API (clé d'API à vérifier)."
    if r.status_code == 429:
        return None, "Trop de demandes en peu de temps. Patientez une minute."
    if r.status_code != 200:
        return None, f"L'analyse a échoué (code {r.status_code})."
    return r.json(), None


def accueil(request):
    resultat, erreur = None, None
    form = AvisForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        texte = form.cleaned_data["texte"]
        reponse, erreur = appeler_api(texte)
        if reponse:
            resultat = Analyse.objects.create(
                texte=texte, sentiment=reponse["sentiment"], confiance=reponse["confiance"],
                ecriture=reponse["ecriture"], mots_decisifs=reponse["mots"],
                version_modele=reponse["version_modele"], id_requete=reponse["id_requete"])
            form = AvisForm()
    return render(request, "avis/accueil.html", {"form": form, "resultat": resultat, "erreur": erreur})


def tableau(request):
    total = Analyse.objects.count()
    par_sentiment = {s: 0 for s, _ in Analyse.SENTIMENTS}
    par_sentiment.update(dict(Analyse.objects.values_list("sentiment").annotate(n=Count("id"))))
    par_ecriture = dict(Analyse.objects.values_list("ecriture").annotate(n=Count("id")))
    lignes = [{"sentiment": s, "n": n, "part": round(100 * n / total) if total else 0}
              for s, n in par_sentiment.items()]
    return render(request, "avis/tableau.html", {
        "total": total, "lignes": lignes, "par_ecriture": par_ecriture,
        "dernieres": Analyse.objects.all()[:15]})
