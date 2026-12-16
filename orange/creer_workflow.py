"""Construit orange/exploration.ows avec l'API d'Orange (a lancer avec le Python d'Orange) :

    & "$env:LOCALAPPDATA\\Programs\\Orange\\python.exe" orange\\creer_workflow.py

Workflow : File (avis_orange.tab) -> Data Table, Distributions, Box Plot
           File -> Test and Score <- Logistic Regression, Random Forest -> Confusion Matrix
           File + Logistic Regression -> Explain Model (module Explain, base sur SHAP)
"""
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from AnyQt.QtWidgets import QApplication  # noqa: E402

app = QApplication([])

from Orange.canvas.config import Config  # noqa: E402
from Orange.widgets.utils.filedialogs import RecentPath  # noqa: E402
from orangecanvas.registry import WidgetRegistry  # noqa: E402
from orangecanvas.scheme import Scheme, SchemeLink, SchemeNode  # noqa: E402
from orangecanvas.scheme.readwrite import scheme_to_ows_stream  # noqa: E402
from orangewidget.workflow.discovery import WidgetDiscovery  # noqa: E402

DOSSIER = Path(__file__).resolve().parent
registre = WidgetRegistry()
WidgetDiscovery(registre).run(Config.widgets_entry_points())
schema = Scheme(title="AvisDarija : exploration sans code",
                description="Avis MDMD (6 000) : distributions, modele de reference, explication SHAP.")


def noeud(nom, titre, x, y):
    n = SchemeNode(registre.widget(nom), title=titre, position=(x, y))
    schema.add_node(n)
    return n


def lien(a, sortie, b, entree):
    out = next(s for s in a.description.outputs if s.name == sortie)
    inp = next(s for s in b.description.inputs if s.name == entree)
    schema.add_link(SchemeLink(a, out, b, inp))


fichier = noeud("Orange.widgets.data.owfile.OWFile", "Avis darija", 80, 260)
fichier.properties = {"recent_paths": [RecentPath(str(DOSSIER / "avis_orange.tab"), "basedir",
                                                  "avis_orange.tab", "avis_orange.tab", "", "")],
                      "source": 0}
table = noeud("Orange.widgets.data.owtable.OWTable", "Tableau des avis", 300, 60)
distrib = noeud("Orange.widgets.visualize.owdistributions.OWDistributions", "Sentiment par ecriture", 300, 160)
boite = noeud("Orange.widgets.visualize.owboxplot.OWBoxPlot", "Longueur par sentiment", 300, 260)
reglog = noeud("Orange.widgets.model.owlogisticregression.OWLogisticRegression", "Regression logistique", 300, 380)
foret = noeud("Orange.widgets.model.owrandomforest.OWRandomForest", "Foret aleatoire", 300, 480)
test = noeud("Orange.widgets.evaluate.owtestandscore.OWTestAndScore", "Test and Score", 520, 420)
matrice = noeud("Orange.widgets.evaluate.owconfusionmatrix.OWConfusionMatrix", "Matrice de confusion", 720, 420)
explique = noeud("orangecontrib.explain.widgets.owexplainmodel.OWExplainModel", "Explication SHAP", 720, 300)

for cible in (table, distrib, boite, test, explique):
    lien(fichier, "Data", cible, "Data")
for modele in (reglog, foret):
    lien(modele, "Learner", test, "Learner")
lien(fichier, "Data", reglog, "Data")
lien(reglog, "Model", explique, "Model")
lien(test, "Evaluation Results", matrice, "Evaluation Results")

with open(DOSSIER / "exploration.ows", "wb") as f:
    scheme_to_ows_stream(schema, f, pretty=True, pickle_fallback=True)
print("exploration.ows :", len(schema.nodes), "widgets,", len(schema.links), "liens")
