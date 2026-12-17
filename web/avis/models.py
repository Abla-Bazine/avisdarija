from django.db import models


class Analyse(models.Model):
    """Un avis analyse par l'API. id_requete relie cette ligne au journal de l'API."""

    SENTIMENTS = [("negatif", "Négatif"), ("neutre", "Neutre"), ("positif", "Positif")]
    ECRITURES = [("arabe", "Écriture arabe"), ("arabizi", "Arabizi")]

    texte = models.TextField(max_length=1000)
    sentiment = models.CharField(max_length=10, choices=SENTIMENTS)
    confiance = models.FloatField()
    ecriture = models.CharField(max_length=10, choices=ECRITURES)
    mots_decisifs = models.JSONField(default=list, blank=True)
    probabilites = models.JSONField(default=dict, blank=True)
    duree_ms = models.FloatField(null=True, blank=True)
    version_modele = models.PositiveIntegerField()
    id_requete = models.CharField(max_length=32, unique=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cree_le"]
        verbose_name = "analyse"

    def __str__(self):
        return f"{self.get_sentiment_display()} ({self.confiance:.0%}) : {self.texte[:40]}"
