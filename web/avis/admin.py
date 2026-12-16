from django.contrib import admin

from .models import Analyse


@admin.register(Analyse)
class AnalyseAdmin(admin.ModelAdmin):
    list_display = ("cree_le", "sentiment", "confiance", "ecriture", "version_modele", "id_requete", "extrait")
    list_filter = ("sentiment", "ecriture", "version_modele")
    search_fields = ("texte", "id_requete")
    readonly_fields = [f.name for f in Analyse._meta.fields]

    @admin.display(description="avis")
    def extrait(self, obj):
        return obj.texte[:60]
