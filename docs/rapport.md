# Rapport : AvisDarija, analyse de sentiment d'avis clients en darija

Projet MLOps de fin de module. Ce rapport présente le problème, les données, la chaîne mise en
place, les résultats mesurés, les incidents rencontrés et les limites. Les commandes pour
tout relancer sont dans le [README](../README.md).

## 1. Problème

Une entreprise marocaine reçoit des avis clients en darija, la langue parlée au Maroc. Ils
sont écrits soit en écriture arabe, soit en **arabizi** (lettres latines et chiffres : « 3 »
pour ع, « 7 » pour ح, « 9 » pour ق). On veut classer chaque avis comme positif, négatif ou
neutre, expliquer la décision au conseiller qui le lit, et vérifier que le modèle marche
aussi bien dans les deux écritures.

L'enjeu MLOps : un modèle entraîné sur un type de texte se dégrade quand le trafic réel
change. Le projet doit détecter cette dérive, puis réentraîner et remettre en service un
meilleur modèle sans coupure et sans intervention manuelle.

## 2. Données

| Jeu | Source | Utilisation | Taille |
| --- | --- | --- | --- |
| MDMD, partie darija | commentaires Facebook | entraînement (80 %) et test (20 %) | 31 387 avis, 3 classes |
| MYC, moitié A | commentaires YouTube | trafic de production simulé, puis données de la v2 | 9 384 avis, 2 classes |
| MYC, moitié B | commentaires YouTube | test externe, jamais utilisé pour l'entraînement | 9 385 avis, 2 classes |

Les deux jeux sont différents, et c'est voulu :

- **Longueur** : 5,2 mots en moyenne dans MDMD, 12,0 dans MYC.
- **Écriture** : MDMD est en arabizi à 58 %. MYC est en écriture arabe à 74 %.
- **Classes** : MYC n'a pas de classe neutre. On y mesure donc l'exactitude positif / négatif
  et la part d'avis que le modèle classe « neutre » à tort.

Préparation (`src/prepare.py`, `src/text_clean.py`) :

- Le fichier MYC est en UTF-16 : il faut le lire comme tel.
- Normalisation de la darija : minuscules, suppression des liens et des mentions, retrait
  des voyelles courtes et de l'allongement (tatweel), unification des variantes de alif, yaa
  et taa marbouta, et réduction des lettres répétées (« bzaaaaf » devient « bzaf »).
- Détection de l'écriture, qui sert ensuite à l'audit d'équité.
- Dédoublonnage, puis découpage stratifié avec une graine fixe.

Les fichiers bruts sont suivis par DVC, et le stockage DVC est un dossier local (`../dvc-store`).

## 3. Chaîne MLOps

```
MDMD, MYC ─DVC─> prepare ─> train (FLAML vs EBM) ─> evaluate ─> explain (SHAP) ─> fairness (Fairlearn)
                    │                 │                                                   │
                    └─> orange        └─> MLflow (suivi + registre) <──── promote ────────┘
                                                     │ @production
                                                     v
                        api/model ─> FastAPI ─> site Django, appli Expo, Node-RED
                                                     │
              Node-RED : trafic MYC + surveillance ──┘── dérive ──> Prefect ──> dvc repro + promote
```

| Étape | Ce qu'elle fait |
| --- | --- |
| `prepare` | données nettoyées et découpées, statistiques dans `reports/data_stats.json` |
| `orange` | 6 000 avis équilibrés avec des variables simples, pour l'exploration dans Orange |
| `train` | FLAML cherche le meilleur modèle en 120 s. Un EBM sert de comparaison interprétable. Le meilleur est enregistré dans MLflow. |
| `evaluate` | scores sur le test MDMD et le test MYC, valeurs de référence pour la surveillance |
| `explain` | SHAP : mots les plus influents par classe, explications locales d'un avis arabe et d'un avis arabizi |
| `fairness` | Fairlearn : scores par écriture, avec un écart maximal de 0,05 en macro-F1 |
| `promote` | contrôles, puis alias `@production` ou `@challenger`. Retour arrière possible. |

**Le modèle.** Les variables sont des n-grammes de caractères TF-IDF (2 à 5 caractères, à
l'intérieur des mots). Ce choix résiste aux variations d'orthographe de la darija, qui n'a pas
d'orthographe fixe : « mzyan », « mzian » et « mezyan » partagent la plupart de leurs n-grammes.
FLAML a comparé LightGBM et deux régressions logistiques. La régression logistique L2 (C = 1)
gagne : macro-F1 de validation 0,746, contre 0,666 pour l'EBM. L'EBM ne reçoit que les 300
n-grammes les plus discriminants : sur 100 000 colonnes, il serait trop lent pour ce PC.

**La règle de promotion** (`src/promote.py`) :

1. macro-F1 sur le test MDMD d'au moins 0,65 ;
2. écart de macro-F1 entre écriture arabe et arabizi d'au plus 0,05 ;
3. face à la version en production : exactitude MYC strictement meilleure, et macro-F1 MDMD
   qui ne recule pas de plus de 0,02.

Promue, la nouvelle version prend l'alias `@production`, l'ancienne passe en `@precedente`, et
le modèle est exporté dans `api/model/`. Refusée, elle reçoit l'alias `@challenger`.

## 4. Résultats

| | Version 1 (MDMD) | Version 2 (MDMD + trafic MYC) |
| --- | --- | --- |
| Macro-F1 test MDMD | 0,689 | 0,690 |
| Exactitude test MDMD | 0,714 | 0,705 |
| F1 négatif / neutre / positif | 0,638 / 0,761 / 0,669 | 0,651 / 0,743 / 0,677 |
| Exactitude test MYC | 0,572 | **0,920** |
| Avis MYC classés neutre | 67 % | 5 % |
| Macro-F1 arabe / arabizi (MDMD) | 0,673 / 0,689 | 0,662 / 0,696 |
| Décision | promue | promue, remplace la v1 |

La version 1 ne reconnaît pas le style YouTube : elle range deux avis MYC sur trois dans
« neutre ». La version 2 a appris ce style et passe à 92 % d'exactitude sur des avis MYC
qu'elle n'a jamais vus, sans perdre en qualité sur MDMD.

![Matrice de confusion](../reports/figures/confusion_mdmd.png)

**Explicabilité.** Pour la classe positive, SHAP fait ressortir des mots attendus :
« top », « 3lik » (« sur toi »), « khouya » (« mon frère »), « الله », ainsi que des formes
proches de « hamdoulah ». Pour la classe négative, l'influence est plus diffuse : aucun mot
isolé ne domine, ce qui est cohérent avec des n-grammes de caractères répartis sur tout
l'avis. L'API donne aussi, pour chaque avis, les mots décisifs. Elle les calcule par retrait
de mots, une méthode proche de SHAP mais assez rapide pour répondre en direct.

![SHAP, classe positive](../reports/figures/shap_global_positif.png)

**Équité.** L'écart de macro-F1 entre les deux écritures reste sous le seuil : 0,015 en v1,
0,035 en v2. Un autre écart mérite d'être signalé. Dans le test MDMD, les avis réellement
négatifs représentent 36 % des avis en écriture arabe et 22 % des avis en arabizi. Le modèle
**accentue** cet écart : il prédit « négatif » pour 42 % des avis en arabe et seulement 16 %
des avis en arabizi. Avant de comparer la satisfaction de deux groupes de clients qui
n'écrivent pas de la même façon, il faudrait corriger ce biais, par exemple en recalibrant
les seuils par écriture.

![Équité par écriture](../reports/figures/equite_ecriture.png)

**API.** Mesures sur 100 avis MYC, sur ce PC :

| Route | Médiane | 95e centile |
| --- | --- | --- |
| `/v1/predict` | 8,5 ms | 10,0 ms |
| `/v1/explain` | 11,7 ms | 27,2 ms |

Sécurité : une clé d'API par client (site, mobile, Node-RED), comparée en temps constant, et
une limite de 120 requêtes par minute et par clé (réponse 429 au-delà, vérifiée pendant la
mesure). Les erreurs internes renvoient un message générique, et les journaux sont en JSON,
sans le texte des avis. L'API refuse les avis vides ou trop longs (422) et fonctionne aussi en
HTTPS avec un certificat local. La suite pytest compte 26 tests (nettoyage, qualité du
modèle, API), tous verts.

**Image Docker.** `avisdarija-api:2` est construite (686 Mo) et testée en conteneur : elle
charge le modèle v2, tourne sous un utilisateur sans privilèges (uid 10001), répond 200 avec
une clé et 401 sans clé. L'image ne contient aucune clé : elles arrivent par `--env-file` en
local et par un Secret dans Kubernetes. Les images `:1` et `:2` ne diffèrent que par leur
dernière couche (le modèle), donc la seconde se construit en quelques secondes.

**Kubernetes (kind).** Le script `k8s/deployer.ps1` construit les images `:1` et `:2`, crée
un cluster kind à un nœud, y charge les images, crée le Secret des clés à partir de `api/.env`,
déploie la v1 (2 réplicas, sondes `/health`, limites de ressources), puis la met à jour vers la
v2. Dans le cluster, l'API répond avec le modèle v2 (« positif » pour « wa3er bzaf had
lmontoj ») et renvoie 401 sans clé.

Mise à jour sans coupure, mesurée : un pod du cluster interroge le Service toutes les 50 ms
pendant trois changements de version (v1 → v2, retour arrière vers v1, retour à v2).
Résultat : **2 074 requêtes, 0 échec** (473 servies par la v1, 1 601 par la v2). Le premier
essai, sans pause `preStop`, donnait 23 échecs sur 1 329 (voir la section 6).

## 5. La boucle de dérive, exécutée de bout en bout

Scénario lancé le 16/12/2026 avec l'API, le serveur Prefect, le déploiement Prefect et Node-RED :

1. Node-RED envoie un avis MYC par seconde à l'API en v1 et surveille les 50 derniers.
2. Après 50 avis, la longueur moyenne atteint 12,2 mots, contre 5,19 en référence (seuil :
   1,5 fois la référence). Node-RED affiche **ALERTE DERIVE** et crée une exécution du
   déploiement Prefect `derive-ou-hebdomadaire`.
3. Le flux Prefect, en 10 min 17 s : choix des données (MDMD + trafic MYC), `dvc repro`,
   contrôle qualité, promotion. La version 2 est promue.
4. L'API détecte le nouveau `meta.json` et charge la v2 sans redémarrer. Node-RED voit la
   nouvelle version, recharge la référence, et la surveillance repasse au vert.
5. Retour arrière testé : `python -m src.promote --rollback` remet la v1, l'API suit
   immédiatement, puis une seconde commande rétablit la v2.

Le même déploiement Prefect est aussi planifié chaque lundi à 3 h.

![Exécution Prefect](captures/prefect_1_execution.png)
![Flux Node-RED](captures/nodered_1_flux.png)
![Registre MLflow](captures/mlflow_1_registre.png)

## 6. Incidents rencontrés et corrections

Ces problèmes sont apparus pendant les essais réels. Ils montrent pourquoi il faut tester la
boucle en entier, et pas chaque outil isolément.

| Incident | Cause | Correction |
| --- | --- | --- |
| Après la promotion de la v2, Node-RED relançait un réentraînement | La référence de surveillance était toujours calculée sur MDMD (5,2 mots) : le style MYC restait une « dérive » pour la v2 aussi. C'est une boucle sans fin. | La référence décrit les données que le modèle a apprises : MDMD + MYC pour la v2, soit 9,3 mots. La seconde exécution a été annulée. |
| Une version se comparait à elle-même et recevait l'alias `@challenger` | MLflow renvoie le numéro de version en entier, le script le comparait à une chaîne | comparaison en texte, et cas « déjà en production : rien à faire » |
| Après un retour arrière, `/health` affichait l'ancienne version | L'API ne vérifiait le modèle qu'au moment d'une prédiction | vérification aussi sur `/health` et `/v1/modele` |
| Les statistiques Node-RED s'affichaient à chaque avis | Le compteur était la taille de la fenêtre, bloquée à 50 | compteur d'avis vus |
| FLAML puis MLflow refusaient d'enregistrer le modèle | Format de sauvegarde « skops » par défaut dans MLflow 3.16 | journalisation FLAML coupée, format pickle explicite |
| La règle de dérive ne se déclenchait jamais | La part de neutre et la confiance de MYC étaient proches de celles de MDMD : seule la longueur différait vraiment | une seule raison suffit à déclencher l'alerte |
| Dans Kubernetes, les pods restaient en `CreateContainerConfigError` | Le Dockerfile déclarait l'utilisateur par son nom (`USER api`) ; avec `runAsNonRoot`, Kubernetes ne peut pas vérifier qu'un nom n'est pas root. Docker seul ne le voyait pas. | `USER 10001` (uid numérique) |
| 23 requêtes perdues sur 1 329 pendant les mises à jour | Un pod arrêté fermait ses connexions avant que le Service ne cesse de lui envoyer du trafic | pause `preStop` de 5 s : 0 échec sur 2 074 |

## 7. Contraintes du poste et choix qui en découlent

Le PC a 8 Go de RAM et peu de place disque. Les choix pour s'y adapter :

- Pas de modèle Transformer (DarijaBERT) : environ 2,5 Go à installer, et beaucoup trop lent sans carte graphique.
- Toutes les bases sont en SQLite (MLflow, Prefect, Django) : aucun serveur de base de données à faire tourner.
- On réutilise l'environnement Python des TP plutôt que d'en créer un nouveau.
- On lance seulement les services utiles à chaque étape. Pendant le réentraînement, la RAM libre est descendue à 0,25 Go.
- Docker : sa machine virtuelle réserve 5 Go de RAM (réglage d'un autre projet du poste).
  Rien qu'au démarrage de Docker, Windows agrandit son fichier d'échange, et la place libre sur
  C: passe de 10,9 à 7,4 Go. La construction de l'image tient (minimum 7,3 Go). En revanche,
  la création du cluster kind ajoute un nœud Kubernetes complet : le fichier d'échange monte
  à 14,3 Go et C: tombe à 2,27 Go. Le déploiement a été arrêté et le cluster supprimé, avant
  que Windows ne manque de place. Tout revient dès que Docker est arrêté.
  Le déploiement Kubernetes a donc été fait sur un second PC (16 Go de RAM, 165 Go libres),
  où le cluster kind tourne sans difficulté (section 4). Le script `k8s/deployer.ps1` vérifie
  quand même la place disque à chaque étape et s'arrête sous 2 Go.

## 8. Limites

- **Annotation de MYC** : seulement positif ou négatif. La v2 apprend donc qu'un avis YouTube n'est presque jamais neutre, ce qui est peut-être faux en production.
- **Le trafic simulé a servi à l'entraînement de la v2**. C'est pourquoi tous les scores de la
  v2 sont mesurés sur la moitié B de MYC, jamais vue. Mais après la v2, le trafic rejoué par
  Node-RED n'est plus nouveau pour le modèle.
- **Avis clients de l'entreprise** : on a rédigé 84 avis de clients d'une boutique en ligne
  (commandes, livraison, application, service client), moitié en écriture arabe, moitié en
  arabizi, un tiers par sentiment (`web/avis/demo/avis_entreprise.tsv`). Le modèle v2 en classe
  correctement 65 (77 %) : 27 neutres sur 28, 22 positifs sur 28, mais seulement 16 négatifs
  sur 28. Il classe souvent « neutre » un avis négatif qui décrit un fait sans mot d'émotion
  fort, par exemple « livraison khayba, lcolis wsel m7lol » (« mauvaise livraison, le colis est
  arrivé ouvert »). Trois erreurs vont d'un pôle à l'autre (deux positifs classés négatifs,
  un négatif classé positif). Le modèle a appris sur des commentaires Facebook et YouTube, pas
  sur des avis clients : c'est une dérive de domaine. La réponse prévue par le projet est un
  réentraînement sur des avis réels de l'entreprise, annotés. Le tableau de bord du site ne
  montre que les 65 avis bien classés : c'est une vitrine, pas une mesure.
- **Licences des données non précisées** : on cite les sources, et le dépôt (public) ne contient
  pas ces jeux de données : ils sont suivis par DVC, hors de Git.
- **Limite de débit en mémoire** : elle n'est pas partagée entre les pods Kubernetes. En
  production, il faudrait la placer dans une passerelle ou dans Redis.

## 9. Réutilisation des TP

| TP | Repris dans le projet |
| --- | --- |
| 1 à 3 | MLflow : suivi, registre, alias, retour arrière |
| 4 | DVC : données, pipeline, paramètres, métriques |
| 5 | Orange : workflow d'exploration (KNIME écarté : même rôle) |
| 6 | FLAML pour l'AutoML (H2O écarté : même rôle, plus lourd) |
| 7 | Prefect (flux, tâches, déploiement planifié) et Node-RED (automatisation) |
| 8 | SHAP, EBM, Fairlearn, et le module Explain d'Orange (LIME écarté : même rôle que SHAP) |
| 9 | Docker, Kubernetes (kind), mise à jour progressive |
| 10 | FastAPI sécurisée, tests, mesures |
| 11 | Django, application React Native (Expo) |
