# AvisDarija : analyse de sentiment d'avis clients en darija

Projet MLOps de fin de module. Le modèle classe un avis client écrit en darija marocaine,
en écriture arabe ou en arabizi (lettres latines et chiffres 3, 7, 9), comme **positif**,
**négatif** ou **neutre**. Autour du modèle, le projet met en place la chaîne complète :
versionnement des données, suivi des expériences, contrôles de qualité et d'équité,
API sécurisée, site web, appli mobile, surveillance de la dérive et réentraînement automatique.

Le rapport détaillé est dans [docs/rapport.md](docs/rapport.md).

## L'histoire que raconte le projet

1. **Version 1** : entraînée sur MDMD (commentaires Facebook en darija), promue en production.
2. **Production simulée** : Node-RED envoie à l'API, chaque seconde, un commentaire YouTube du jeu MYC.
3. **Dérive détectée** : les textes sont 2 fois plus longs que ceux de l'entraînement, et Node-RED déclenche une alerte.
4. **Version 2** : Prefect lance le réentraînement (MDMD + trafic MYC). La version n'est promue
   que si elle fait mieux sur un test MYC jamais vu et reste équitable entre écriture arabe et arabizi.
5. **Mise en service sans coupure** : l'API recharge le nouveau modèle à chaud. Dans Kubernetes, ça passe par une mise à jour progressive.

| | Version 1 (MDMD) | Version 2 (MDMD + MYC) |
| --- | --- | --- |
| Macro-F1 sur le test MDMD (3 classes) | 0,689 | 0,690 |
| Exactitude sur le test externe MYC (positif / négatif) | 0,572 | **0,920** |
| Avis MYC classés « neutre » à tort | 67 % | 5 % |
| Écart de macro-F1 arabe / arabizi | 0,015 | 0,035 (seuil 0,05) |

## Outils : un outil par rôle

| Rôle | Outil | Où |
| --- | --- | --- |
| Versionnement du code | Git | tout le dépôt |
| Versionnement des données et pipeline | DVC | `dvc.yaml`, `data/raw/*.dvc` |
| Exploration visuelle | Orange | `orange/exploration.ows` |
| AutoML | FLAML | `src/train.py` |
| Modèle interprétable de comparaison | EBM (InterpretML) | `src/train.py` |
| Suivi des expériences et registre | MLflow | `mlflow.db`, alias `@production` |
| Explicabilité | SHAP | `src/explain.py` |
| Équité | Fairlearn | `src/fairness.py` |
| Tests | pytest | `tests/` |
| API | FastAPI | `api/app/` |
| Conteneur | Docker | `api/Dockerfile` |
| Orchestration de conteneurs | Kubernetes (kind) | `k8s/` |
| Orchestration du réentraînement | Prefect | `flows/retrain_flow.py` |
| Automatisation et surveillance | Node-RED | `automation/flows.json` |
| Site web | Django | `web/` |
| Appli mobile | React Native (Expo) | `mobile/` |

## Structure

```
projet-avisdarija/
├── data/raw/            MDMD.csv et MYC.csv (suivis par DVC, pas par Git)
├── data/processed/      train, test, myc_trafic, myc_test (produits par DVC)
├── src/                 pipeline : download, prepare, orange_export, train, evaluate,
│                        explain, fairness, promote, text_clean (normalisation de la darija)
├── orange/              données d'exploration (.tab) et workflow Orange (.ows)
├── reports/             métriques JSON et figures (matrice de confusion, SHAP, équité)
├── api/                 API FastAPI, Dockerfile, modèle exporté (api/model/)
├── k8s/                 Deployment, Service, script de déploiement kind
├── flows/               flux Prefect de réentraînement
├── automation/          flux Node-RED (trafic + surveillance + déclenchement)
├── web/                 site Django (analyse d'un avis, tableau de bord, administration)
├── mobile/              appli Expo
├── tests/               tests pytest
├── docs/                rapport et captures d'écran
├── dvc.yaml · params.yaml · run.ps1 · env.ps1 · requirements.txt
```

## Installation

Sur le PC du projet, l'environnement Python des TP contient déjà tout :

```powershell
cd C:\Users\pc\Desktop\projet-avisdarija
. .\env.ps1
```

Sur un autre PC (Python 3.11) :

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
. .\env.ps1
python -m src.download          # ou : dvc pull, si le stockage DVC est accessible
```

Copier ensuite chaque `.env.example` en `.env` (`api/`, `web/`, `mobile/`, `automation/`) et
y mettre des clés d'API. Les fichiers `.env` ne sont jamais versionnés.

## Lancer le pipeline

```powershell
.\run.ps1          # dvc repro -> promotion MLflow -> tests
```

DVC ne recalcule que les étapes dont les entrées ont changé. Tous les réglages sont dans
`params.yaml`. `include_myc_traffic: false` donne la version 1, `true` la version 2.

Commandes utiles :

```powershell
dvc dag                                    # le graphe des étapes
dvc metrics show reports/metrics.json      # les scores
python -m src.promote --rollback           # remet la version @precedente en production
mlflow ui --backend-store-uri sqlite:///mlflow.db --port 5000
```

## Lancer les services

Chaque service dans son propre terminal, après `. .\env.ps1`. Ne lancer que ce dont on a besoin :
le PC n'a que 8 Go de RAM.

| Service | Commande | Adresse |
| --- | --- | --- |
| API | `python -m uvicorn api.app.main:app --port 8010` | http://127.0.0.1:8010/docs |
| Site Django | `python web/manage.py runserver 8080` | http://127.0.0.1:8080 |
| Appli mobile (web) | `cd mobile ; npx expo start --web --port 8081` | http://localhost:8081 |
| MLflow | voir ci-dessus | http://127.0.0.1:5000 |
| Prefect (serveur) | `prefect server start` | http://127.0.0.1:4200 |
| Prefect (déploiement) | `$env:PREFECT_API_URL='http://127.0.0.1:4200/api' ; python flows/retrain_flow.py serve` | |
| Node-RED | `.\automation\lancer.ps1` | http://127.0.0.1:1880 |

**Le port 8000 n'est pas utilisé**, parce qu'il est pris par un autre projet quand Docker tourne. L'API locale est sur 8010.

Administration Django (http://127.0.0.1:8080/admin/) : créer un compte une fois avec
`python web/manage.py createsuperuser`. Elle reprend l'en-tête et les couleurs du site ; les analyses
y sont en lecture seule (elles viennent de l'API), filtrables par sentiment, écriture et version du modèle.

Remplir le tableau de bord avec les avis de démonstration (84 avis de clients d'une boutique en
ligne, `web/avis/demo/avis_entreprise.tsv`), l'API étant lancée :
`python web/manage.py importer_avis --vider --seulement-justes`. La commande affiche combien
d'avis le modèle classe bien (65 sur 84) ; avec `--seulement-justes`, seuls ceux-là sont gardés.

Appli sur un vrai téléphone (Expo Go) : lancer l'API avec `--host 0.0.0.0`, mettre l'adresse IP
du PC dans `EXPO_PUBLIC_API_URL` (`mobile/.env`), puis `npx expo start` et scanner le QR code.

API en HTTPS (certificat local de test) :

```powershell
python api/certs.py
python -m uvicorn api.app.main:app --port 8443 --ssl-keyfile api/certs/cle.pem --ssl-certfile api/certs/cert.pem
```

## Démonstration de la boucle de dérive

1. Remettre la version 1 en production : `python -m src.promote --rollback`
   (la v1 est en `@precedente`). L'API la recharge à chaud.
2. Lancer l'API, le serveur Prefect, le déploiement Prefect, puis Node-RED.
3. Au bout d'environ 50 secondes, Node-RED affiche **ALERTE DERIVE** (textes plus longs) et lance
   le réentraînement. On peut aussi cliquer sur **Reentrainer maintenant**.
4. Dans Prefect, l'exécution `reentrainement-avis-darija` prend environ 10 minutes sur ce PC.
5. Le pipeline n'a pas changé : DVC saute l'entraînement, et la promotion compare la v2 déjà
   entraînée à la v1 en production. La v2 gagne, l'API passe en version 2 sans redémarrage,
   Node-RED recharge la nouvelle référence et l'alerte cesse.
   Pour tout réentraîner depuis zéro : `dvc repro --force`, puis `python -m src.promote`.

## Docker et Kubernetes

```powershell
.\k8s\deployer.ps1            # images :1 et :2, cluster kind, déploiement v1 puis mise à jour vers v2
kubectl port-forward service/avisdarija-api 8011:80
kubectl rollout undo deployment/avisdarija-api
.\k8s\deployer.ps1 -Nettoyer  # supprime le cluster et les images (rend la place disque)
```

Le script vérifie la place sur C: et s'arrête sous 2 Go.

État (16/12/2026) : déploiement réussi. Les 2 pods tournent en v2, l'API répond dans le
cluster, et la mise à jour progressive se fait sans coupure (0 échec sur 2 074 requêtes
pendant trois changements de version). Le déploiement a été fait sur un PC de 16 Go de RAM.
Sur une machine de 8 Go, kind fait saturer la RAM et le disque : voir la section 7 du rapport.
L'image seule se teste aussi sans cluster :
`docker run --env-file api/.env -p 8012:8000 avisdarija-api:2`.

## Explorer les données dans Orange

1. Ouvrir Orange, puis **File > Open** et choisir `orange/exploration.ows`.
2. Le widget **Avis darija** charge `orange/avis_orange.tab` : 6 000 avis MDMD équilibrés,
   avec des variables simples (nombre de mots, chiffres arabizi, émojis, points
   d'exclamation) et 40 mots-indicateurs. Le texte des avis n'est pas copié : ce sont de vrais
   commentaires Facebook, souvent grossiers. Les avis grossiers sont aussi écartés avant le choix
   des 40 mots (`src/vulgarite.py`).
3. Le workflow montre : la table, la distribution du sentiment par écriture, la longueur
   par sentiment, une régression logistique et une forêt aléatoire comparées dans
   **Test and Score**, la matrice de confusion, puis l'explication SHAP du modèle.
4. Si le fichier n'est pas trouvé, double-cliquer sur **Avis darija** et choisir `avis_orange.tab`.

Le fichier `.tab` est produit par l'étape DVC `orange` (`src/orange_export.py`). Le workflow peut
être recréé avec `orange/creer_workflow.py`, à lancer avec le Python d'Orange.

## Données et licences

- **MDMD** (Moroccan Darija Multi-Domain), [Hugging Face otmangi/MDMD](https://huggingface.co/datasets/otmangi/MDMD).
  On garde la partie darija : 31 393 commentaires annotés positif, négatif ou neutre (31 387 après
  dédoublonnage ; 80 % entraînement, 20 % test).
- **MYC** (Moroccan YouTube Corpus), [GitHub MouadJb/MYC](https://github.com/MouadJb/MYC) :
  19 991 commentaires YouTube positifs ou négatifs (18 769 après dédoublonnage), coupés en deux
  moitiés : le trafic simulé (9 384) et le test externe (9 385).

Les licences de ces deux jeux ne sont pas précisées : on les cite, et le dépôt ne contient **pas
ces jeux de données** : ils sont suivis par DVC (seuls les fichiers `.dvc` sont dans Git) et se
téléchargent depuis les liens ci-dessus.
