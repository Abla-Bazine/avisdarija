import re
from collections import Counter, defaultdict
from datetime import timedelta

import requests
from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import AvisForm
from .models import Analyse

ORDRE = ["negatif", "neutre", "positif"]
NOMS = dict(Analyse.SENTIMENTS)
# Avis de clients de l'entreprise (web/avis/demo/avis_entreprise.tsv), un par ecriture et par sentiment
EXEMPLES = [
    ("Arabizi · positif", "lmontoj zwin bzaf o ljawda mzyana, tbarkellah 3likom"),
    ("Arabizi · négatif", "ana machi radi 3la had lcommande, khayba bzaf"),
    ("Arabizi · neutre", "wach kayn livraison l Tanger?"),
    ("Arabe · positif", "المنتوج زوين بزاف والجودة مزيانة، تبارك الله عليكم"),
    ("Arabe · négatif", "خدمة الزبناء خايبة بزاف، ما كيجاوبوش"),
    ("Arabe · neutre", "واش كاين التوصيل لطنجة؟"),
]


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


def enregistrer(texte: str, reponse: dict) -> Analyse:
    """Garde une analyse renvoyee par l'API (utilise par le site et par la commande importer_avis)."""
    return Analyse.objects.create(
        texte=texte, sentiment=reponse["sentiment"], confiance=reponse["confiance"],
        ecriture=reponse["ecriture"], mots_decisifs=reponse["mots"],
        probabilites=reponse.get("probabilites", {}), duree_ms=reponse.get("duree_ms"),
        version_modele=reponse["version_modele"], id_requete=reponse["id_requete"])


def detail_resultat(a: Analyse) -> dict:
    """Prepare l'affichage d'une analyse : barres de probabilite, poids des mots, texte surligne."""
    texte = a.texte
    probas = [{"cle": c, "nom": NOMS[c], "pct": round(100 * a.probabilites.get(c, 0), 1),
               "choisi": c == a.sentiment} for c in ORDRE] if a.probabilites else []

    mots = a.mots_decisifs or []
    plus_fort = max((abs(m["poids"]) for m in mots), default=0) or 1
    barres = [{"mot": m["mot"], "poids": m["poids"], "pour": m["poids"] > 0,
               "largeur": round(50 * abs(m["poids"]) / plus_fort, 1),
               "points": round(100 * m["poids"], 1), "ecart": round(100 * abs(m["poids"]), 1)} for m in mots]

    # Texte decoupe en morceaux : chaque mot garde son poids, pour le surligner dans la page.
    poids = {}
    for m in mots:
        poids.setdefault(m["mot"], m["poids"])
    morceaux = []
    for bout in re.findall(r"\w+|\W+", texte):
        p = poids.get(bout)
        if p is None:
            morceaux.append({"t": bout})
        else:
            morceaux.append({"t": bout, "pour": p > 0, "force": round(0.18 + 0.62 * abs(p) / plus_fort, 2),
                             "points": round(100 * p, 1)})
    return {"probas": probas, "barres": barres, "morceaux": morceaux,
            "n_mots": len(texte.split()), "duree_ms": a.duree_ms, "confiance_pct": round(100 * a.confiance, 1)}


def page_analyse(request, form, resultat=None, erreur=None):
    return render(request, "avis/accueil.html", {
        "form": form, "resultat": resultat, "detail": detail_resultat(resultat) if resultat else None,
        "erreur": erreur, "exemples": EXEMPLES, "recentes": Analyse.objects.all()[:6], "page": "accueil"})


def accueil(request):
    form = AvisForm(request.POST or None)
    erreur = None
    if request.method == "POST" and form.is_valid():
        reponse, erreur = appeler_api(form.cleaned_data["texte"])
        if reponse:
            # Redirection apres envoi : recharger la page ne renvoie pas le formulaire.
            return redirect("analyse", id_requete=enregistrer(form.cleaned_data["texte"], reponse).id_requete)
    return page_analyse(request, form, erreur=erreur)


def analyse(request, id_requete):
    return page_analyse(request, AvisForm(), resultat=get_object_or_404(Analyse, id_requete=id_requete))


def repartition(qs) -> dict:
    """Effectifs et parts par sentiment, dans l'ordre negatif -> neutre -> positif."""
    n = dict(qs.values_list("sentiment").annotate(n=Count("id")))
    total = sum(n.values())
    return {"total": total, "parts": [
        {"cle": c, "nom": NOMS[c], "n": n.get(c, 0),
         "pct": round(100 * n.get(c, 0) / total, 1) if total else 0} for c in ORDRE]}


def tableau(request):
    tout = Analyse.objects.all()
    filtres = {"ecriture": request.GET.get("ecriture", ""), "version": request.GET.get("version", ""),
               "q": request.GET.get("q", "").strip(), "sentiment": request.GET.get("sentiment", "")}
    qs = tout
    if filtres["ecriture"] in ("arabe", "arabizi"):
        qs = qs.filter(ecriture=filtres["ecriture"])
    if filtres["version"].isdigit():
        qs = qs.filter(version_modele=int(filtres["version"]))
    if filtres["q"]:
        qs = qs.filter(Q(texte__icontains=filtres["q"]) | Q(id_requete__icontains=filtres["q"]))

    global_ = repartition(qs)
    total = global_["total"]
    pct = {p["cle"]: p["pct"] for p in global_["parts"]}
    maintenant = timezone.localtime()
    debut_jour = maintenant.replace(hour=0, minute=0, second=0, microsecond=0)
    kpi = {
        "total": total,
        "aujourdhui": qs.filter(cree_le__gte=debut_jour).count(),
        "net": round(pct["positif"] - pct["negatif"], 1),
        "confiance": round(100 * (qs.aggregate(m=Avg("confiance"))["m"] or 0), 1),
        "arabizi": round(100 * qs.filter(ecriture="arabizi").count() / total, 1) if total else 0,
    }

    # Activite des 14 derniers jours, empilee par sentiment
    jours = [(debut_jour - timedelta(days=i)).date() for i in range(13, -1, -1)]
    compte = defaultdict(Counter)
    for cree, s in qs.filter(cree_le__gte=debut_jour - timedelta(days=13)).values_list("cree_le", "sentiment"):
        compte[timezone.localtime(cree).date()][s] += 1
    plus_haut = max((sum(compte[j].values()) for j in jours), default=0) or 1
    activite = []
    for j in jours:
        n = sum(compte[j].values())
        activite.append({"jour": j, "n": n, "hauteur": round(100 * n / plus_haut, 1),
                         "segments": [{"cle": c, "nom": NOMS[c], "n": compte[j][c],
                                       "part": round(100 * compte[j][c] / n, 1) if n else 0}
                                      for c in reversed(ORDRE) if compte[j][c]]})

    groupes_ecriture = [{"nom": nom, **repartition(qs.filter(ecriture=cle))}
                        for cle, nom in Analyse.ECRITURES]
    versions = sorted(set(tout.values_list("version_modele", flat=True)))
    groupes_version = [{"nom": f"Modèle v{v}", **repartition(qs.filter(version_modele=v))} for v in versions]

    # Mots qui ont le plus souvent fait pencher la decision, par sentiment
    leviers = {"positif": Counter(), "negatif": Counter()}
    for s, mots in qs.filter(sentiment__in=leviers).values_list("sentiment", "mots_decisifs")[:1000]:
        for m in mots or []:
            if m.get("poids", 0) > 0 and len(m.get("mot", "")) > 2:   # sans les mots-outils courts
                leviers[s][m["mot"].lower()] += 1
    mots_cles = {s: [{"mot": m, "n": n} for m, n in c.most_common(8)] for s, c in leviers.items()}

    liste = qs.filter(sentiment=filtres["sentiment"]) if filtres["sentiment"] in ORDRE else qs
    page = Paginator(liste, 12).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    params_onglets = params.copy()
    params_onglets.pop("sentiment", None)

    return render(request, "avis/tableau.html", {
        "page": "tableau", "kpi": kpi, "global": global_, "activite": activite,
        "groupes": groupes_ecriture + groupes_version, "mots_cles": mots_cles,
        "filtres": filtres, "versions": versions, "liste": page, "params": params.urlencode(),
        "params_onglets": params_onglets.urlencode(),
        "onglets": [{"cle": "", "nom": "Tous", "n": total}] + [
            {"cle": p["cle"], "nom": p["nom"], "n": p["n"]} for p in reversed(global_["parts"])],
        "filtre_actif": bool(filtres["ecriture"] or filtres["version"] or filtres["q"])})
