from django.urls import path

from . import views

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("analyse/<str:id_requete>/", views.analyse, name="analyse"),
    path("tableau/", views.tableau, name="tableau"),
]
