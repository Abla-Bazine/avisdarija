from django import forms


class AvisForm(forms.Form):
    """Validation cote site avant tout appel a l'API (TP 11) : texte present et pas trop long."""

    texte = forms.CharField(
        label="Avis du client", max_length=1000,
        widget=forms.Textarea(attrs={"rows": 4, "dir": "auto",
                                     "placeholder": "ex. khdma mzyana, tbarklah 3likom  /  الخدمة ما عجباتنيش"}))

    def clean_texte(self):
        texte = self.cleaned_data["texte"].strip()
        if len(texte) < 2:
            raise forms.ValidationError("L'avis est trop court pour être analysé.")
        return texte
