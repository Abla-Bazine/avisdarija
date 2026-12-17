# Image de l'API AvisDarija. A construire depuis la racine du projet :
#   docker build -f api/Dockerfile -t avisdarija-api:1 .
# Ordre des instructions (TP 9) : les dependances changent rarement, le code et le modele
# souvent ; on copie donc requirements.txt d'abord pour garder le cache de pip.
# python:3.12-slim : deja present sur le poste (pas de telechargement, place disque partagee).
# Le modele est un pickle scikit-learn : ce sont les versions des bibliotheques (epinglees
# dans requirements.txt) qui doivent correspondre, pas la version mineure de Python.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MODEL_DIR=/app/model

# libgomp1 : necessaire a LightGBM (si FLAML le retient comme champion)
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY api/requirements.txt .
# Delai et nouvelles tentatives : la connexion du poste peut etre lente (echec constate sans).
RUN pip install --no-cache-dir --default-timeout=120 --retries 10 -r requirements.txt

# Code partage avec le pipeline (nettoyage de la darija, construction du pipeline)
COPY src/__init__.py src/text_clean.py src/modeles.py ./src/
COPY api/app ./app
COPY api/model ./model

# Utilisateur sans privileges (TP 10) ; aucun secret dans l'image : API_KEYS vient
# de l'environnement (--env-file en local, Secret Kubernetes en production).
RUN useradd --create-home --uid 10001 api && chown -R api /app
# uid numerique, pas le nom : avec runAsNonRoot, Kubernetes refuse un nom d'utilisateur
# (il ne peut pas verifier que ce n'est pas root) -> CreateContainerConfigError.
USER 10001

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
