from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "AvisDarija : administration"
admin.site.site_title = "AvisDarija"
admin.site.index_title = "Administration"
admin.site.enable_nav_sidebar = False   # pas de barre laterale : l'en-tete du site suffit
admin.site.site_url = None   # le lien « Voir le site » est remplace par le menu du site dans l'en-tete

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("avis.urls")),
]
