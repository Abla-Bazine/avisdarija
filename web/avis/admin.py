from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from django.utils.timezone import localtime

from .models import Analyse

NOMS = dict(Analyse.SENTIMENTS)


def pct(x: float) -> str:
    return f"{x:.0%}".replace("%", " %")


@admin.register(Analyse)
class AnalyseAdmin(admin.ModelAdmin):
    """Les analyses viennent de l'API : on les consulte (et on peut en supprimer), on ne les cree ni ne les modifie."""

    list_display = ("date", "pastille_sentiment", "confiance_pct", "ecriture_aff", "version", "extrait")   # id de requete : dans la fiche et la recherche
    list_display_links = ("date", "extrait")
    list_filter = ("sentiment", "ecriture", "version_modele")
    search_fields = ("texte", "id_requete")
    list_per_page = 25
    # fiche d'une analyse : memes informations que la page du site, mises en forme
    fields = readonly_fields = ("texte", "pastille_sentiment", "confiance_pct", "probabilites_lisibles", "mots_lisibles",
                                "ecriture_aff", "version", "duree", "id_req", "date", "lien_site")

    # intitules en francais accentue (les noms des champs du modele n'ont pas d'accents)
    @admin.display(description="date", ordering="cree_le")
    def date(self, obj):
        return localtime(obj.cree_le).strftime("%d/%m/%Y %H:%M") if obj.cree_le else "—"

    @admin.display(description="écriture", ordering="ecriture")
    def ecriture_aff(self, obj):
        return obj.get_ecriture_display()

    @admin.display(description="modèle", ordering="version_modele")
    def version(self, obj):
        return f"v{obj.version_modele}"

    @admin.display(description="durée")
    def duree(self, obj):
        return "—" if obj.duree_ms is None else f"{obj.duree_ms:.1f} ms".replace(".", ",")

    @admin.display(description="id de requête", ordering="id_requete")
    def id_req(self, obj):
        return obj.id_requete

    @admin.display(description="sentiment", ordering="sentiment")
    def pastille_sentiment(self, obj):
        # memes pastilles que le site (commun.css)
        return format_html('<span class="pastille {}">{}</span>', obj.sentiment, obj.get_sentiment_display())

    @admin.display(description="confiance", ordering="confiance")
    def confiance_pct(self, obj):
        return pct(obj.confiance)

    @admin.display(description="avis")
    def extrait(self, obj):
        return obj.texte if len(obj.texte) <= 46 else obj.texte[:46] + "…"

    @admin.display(description="probabilités")
    def probabilites_lisibles(self, obj):
        if not obj.probabilites:
            return "—"
        lignes = format_html_join("", '<div class="proba {}"><span>{}</span><span class="rail"><i style="width:{}%"></i></span>'
                                      '<span class="val">{}</span></div>',
                                  ((c, NOMS.get(c, c), round(p * 100, 1), pct(p))
                                   for c, p in sorted(obj.probabilites.items(), key=lambda kv: -kv[1])))
        return format_html('<div class="fiche-probas">{}</div>', lignes)

    @admin.display(description="mots décisifs")
    def mots_lisibles(self, obj):
        if not obj.mots_decisifs:
            return "—"
        mots = format_html_join("", "<span>{}<small>{}</small></span>",
                                ((m.get("mot", ""), f"{m.get('poids', 0):+.3f}".replace(".", ","))
                                 for m in obj.mots_decisifs))
        return format_html('<div class="fiche-mots" dir="auto">{}</div>', mots)

    @admin.display(description="sur le site")
    def lien_site(self, obj):
        return format_html('<a class="lien-site" href="{}">Ouvrir la page de cette analyse →</a>',
                           reverse("analyse", args=[obj.id_requete]))

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        return super().changelist_view(request, {"title": "Analyses", **(extra_context or {})})

    def change_view(self, request, object_id, form_url="", extra_context=None):
        return super().change_view(request, object_id, form_url, {"title": "Détail de l'analyse", **(extra_context or {})})
