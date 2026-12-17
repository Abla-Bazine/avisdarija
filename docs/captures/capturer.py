"""Captures d'ecran du projet, prises avec le navigateur Brave du poste (pilote par Playwright,
sans fenetre). Usage : python docs/captures/capturer.py SCENARIO [SCENARIO ...]
Scenarios : site, tableau, mobile, mobile_erreur, mlflow, prefect, nodered"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BRAVE = r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
DOSSIER = Path(__file__).parent
SITE, MOBILE = "http://127.0.0.1:8080", "http://localhost:8081"
MLFLOW, PREFECT, NODERED = "http://127.0.0.1:5000", "http://127.0.0.1:4200", "http://127.0.0.1:1880"

AVIS_ARABIZI = "service mzyan bzaf, tbarklah 3likom"
AVIS_ARABE = "الخدمة خايبة بزاف ما عجبتنيش"


def site(page, texte, nom):
    page.goto(SITE)
    page.fill("textarea", texte)
    page.click("button.btn")                      # le bouton Analyser (pas celui du theme)
    page.wait_for_url("**/analyse/**")
    page.wait_for_timeout(800)                    # fin de l'animation d'apparition
    page.screenshot(path=DOSSIER / nom, full_page=True)


def mobile(page, texte, nom, attente="Mots decisifs"):
    page.goto(MOBILE)
    page.get_by_text("Analyser").wait_for(timeout=180_000)     # premiere compilation Expo
    page.get_by_test_id("saisie").fill(texte)
    page.get_by_text("Analyser").click()
    page.get_by_text(attente).first.wait_for(timeout=20_000)
    page.screenshot(path=DOSSIER / nom)
    print("ecran :", " | ".join(l.strip() for l in page.inner_text("body").splitlines() if l.strip()))


def fermer_invitations(page):
    """Ferme les fenetres d'invitation de Prefect et de Node-RED si elles s'affichent."""
    for texte in ("Skip", "Non, ne pas activer les notifications", "No, do not enable notifications"):
        bouton = page.get_by_role("button", name=texte)
        if bouton.count():
            bouton.first.click()
            page.wait_for_timeout(500)
    for nom in ("Close", "Fermer"):                     # panneau Assistant de MLflow
        bouton = page.locator(f"button[aria-label='{nom}']")
        if bouton.count():
            bouton.first.click()
            page.wait_for_timeout(500)
    tour = page.locator(".red-ui-tourGuide-popover button.red-ui-tourGuide-popover-close, "
                        ".red-ui-tourGuide-popover .fa-times")   # visite guidee de Node-RED
    if tour.count():
        tour.first.click()
        page.wait_for_timeout(500)


def capturer(page, url, nom, attendre=None, delai=1500):
    page.goto(url)
    if attendre:
        page.get_by_text(attendre).first.wait_for(timeout=30_000)
    page.wait_for_timeout(delai)
    fermer_invitations(page)
    page.screenshot(path=DOSSIER / nom)


def main(scenarios):
    with sync_playwright() as p:
        navigateur = p.chromium.launch(executable_path=BRAVE, headless=True)
        for scenario in scenarios:
            taille = {"width": 390, "height": 844} if scenario.startswith("mobile") else {"width": 1280, "height": 800}
            page = navigateur.new_page(viewport=taille, locale="fr-FR")
            if scenario == "site":
                site(page, AVIS_ARABIZI, "site_1_arabizi.png")
                site(page, AVIS_ARABE, "site_2_arabe.png")
            elif scenario == "tableau":
                page.goto(SITE + "/tableau/")
                page.screenshot(path=DOSSIER / "site_3_tableau.png", full_page=True)
            elif scenario == "mobile":
                page.goto(MOBILE)
                page.get_by_text("Analyser").wait_for(timeout=180_000)
                page.screenshot(path=DOSSIER / "mobile_1_saisie.png")
                mobile(page, AVIS_ARABIZI, "mobile_2_resultat.png")
            elif scenario == "mobile_erreur":
                mobile(page, AVIS_ARABE, "mobile_3_erreur.png", attente=sys.argv[-1])
            elif scenario == "mlflow":
                capturer(page, MLFLOW + "/#/models/avis-darija", "mlflow_1_registre.png", "avis-darija", 3000)
                capturer(page, MLFLOW + "/#/experiments", "mlflow_2_experiences.png", None, 3000)
            elif scenario == "prefect":
                capturer(page, PREFECT + "/runs/flow-run/" + sys.argv[-1], "prefect_1_execution.png", None, 5000)
                capturer(page, PREFECT + "/deployments", "prefect_2_deploiement.png", None, 4000)
            elif scenario == "nodered":
                capturer(page, NODERED, "nodered_1_flux.png", None, 4000)
            page.close()
            print("captures enregistrees pour", scenario)
        navigateur.close()


if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.isidentifier()])
