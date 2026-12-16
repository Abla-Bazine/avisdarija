from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "AvisDarija : administration"
admin.site.site_title = "AvisDarija"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("avis.urls")),
]
