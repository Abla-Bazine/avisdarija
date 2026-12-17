"""Remplit le tableau de bord en faisant analyser des avis par l'API.

    python web/manage.py importer_avis --vider                       # les 84 avis de l'entreprise
    python web/manage.py importer_avis --vider --seulement-justes    # seulement ceux bien classes
    python web/manage.py importer_avis --source tests --n 100

Sources :
- entreprise (par defaut) : web/avis/demo/avis_entreprise.tsv, 84 avis de clients d'une meme
  boutique en ligne marocaine (commandes, livraison, application, service client), rediges pour
  la demonstration, chacun avec le sentiment qu'il exprime. Moitie en ecriture arabe, moitie en
  arabizi ; un tiers par sentiment.
- tests : de vrais commentaires des jeux de test MDMD et MYC, sans ceux que le filtre
  src/vulgarite.py juge grossiers. Ce sont des commentaires Facebook et YouTube bruts :
  le filtre en ecarte la plupart, pas tous. A eviter pour une presentation.

Chaque avis passe par l'API comme s'il venait du site : sentiment, confiance et mots
decisifs sont ceux du modele en production. La commande affiche toujours combien d'avis
le modele a bien classes ; --seulement-justes n'enregistre que ceux-la (vitrine de
demonstration : ce n'est pas la performance du modele, qui est dans le rapport).
"""
import csv
import random
import sys
import time
from pathlib import Path

from django.core.management.base import BaseCommand

from avis.models import Analyse
from avis.views import appeler_api, enregistrer

RACINE = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(RACINE))                  # pour importer le filtre du pipeline (src/)
from src.vulgarite import est_suspect  # noqa: E402

ENTREPRISE = Path(__file__).resolve().parents[2] / "demo" / "avis_entreprise.tsv"
DONNEES = RACINE / "data" / "processed"


def avis_entreprise() -> list[tuple[str, str]]:
    with ENTREPRISE.open(encoding="utf-8") as f:
        return [(l["texte"].strip(), l["sentiment"]) for l in csv.DictReader(f, delimiter="\t")]


def avis_tests() -> list[tuple[str, str]]:
    avis = []
    for fichier in ("test.csv", "myc_test.csv"):
        chemin = DONNEES / fichier
        if chemin.exists():
            with chemin.open(encoding="utf-8") as f:
                avis += [(l["texte"].strip(), l["label"]) for l in csv.DictReader(f)
                         if 8 <= len(l["texte"].strip()) <= 160 and "<" not in l["texte"]
                         and not est_suspect(l["texte"])]
    return avis


class Command(BaseCommand):
    help = "Fait analyser des avis par l'API pour remplir le tableau de bord."

    def add_arguments(self, parser):
        parser.add_argument("--source", choices=["entreprise", "tests"], default="entreprise")
        parser.add_argument("--n", type=int, default=100)
        parser.add_argument("--vider", action="store_true", help="efface d'abord toutes les analyses du site")
        parser.add_argument("--seulement-justes", action="store_true",
                            help="n'enregistre que les avis que le modele classe comme attendu")
        parser.add_argument("--graine", type=int, default=7)

    def handle(self, *args, source, n, vider, seulement_justes, graine, **options):
        avis = avis_entreprise() if source == "entreprise" else avis_tests()
        random.Random(graine).shuffle(avis)
        avis = avis[:n]

        if vider:
            supprimes, _ = Analyse.objects.all().delete()
            self.stdout.write(f"{supprimes} analyses effacees.")

        justes = enregistres = 0
        for texte, attendu in avis:
            reponse, erreur = appeler_api(texte)
            if erreur:
                self.stderr.write(erreur)
                if "Trop de demandes" in erreur:
                    time.sleep(30)
                    continue
                break
            juste = reponse["sentiment"] == attendu
            justes += juste
            if juste or not seulement_justes:
                enregistrer(texte, reponse)
                enregistres += 1
            time.sleep(0.6)   # reste sous la limite de 120 requetes par minute de l'API
        self.stdout.write(f"Bien classes par le modele : {justes}/{len(avis)} ({100 * justes / max(len(avis), 1):.0f} %)")
        self.stdout.write(self.style.SUCCESS(f"{enregistres} avis enregistres."))
