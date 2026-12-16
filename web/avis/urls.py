from django.urls import path

from . import views

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("tableau/", views.tableau, name="tableau"),
]
