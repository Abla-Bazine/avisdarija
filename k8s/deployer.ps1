# Deploiement Kubernetes (kind) de l'API, avec mise a jour progressive v1 -> v2.
#
#   .\k8s\deployer.ps1              construit les images :1 et :2, cree le cluster, deploie :1 puis :2
#   .\k8s\deployer.ps1 -Nettoyer    supprime le cluster et les images du projet (rend la place disque)
#
# Prerequis : Docker Desktop demarre, navigateur et applications lourdes fermes (8 Go de RAM),
# au moins 4 Go libres sur C:. Le script s'arrete de lui-meme si la place descend sous 2 Go.
param([switch]$Nettoyer)
$racine = Split-Path $PSScriptRoot -Parent
Set-Location $racine
. .\env.ps1 | Out-Null
$cluster = 'avisdarija'

function Test-Place([double]$minimum) {
    $libre = (Get-Volume -DriveLetter C).SizeRemaining / 1GB
    Write-Host ("C: libre : {0:N2} Go" -f $libre)
    if ($libre -lt $minimum) { throw "Moins de $minimum Go libres sur C: : arret pour proteger le PC." }
}

function Invoke-Etape([string]$titre, [scriptblock]$action) {
    Write-Host "`n== $titre" -ForegroundColor Cyan
    & $action
}

function Assert-Ok([string]$quoi) {
    # Les commandes natives (docker, kind, kubectl) ne levent pas d'exception : on lit leur code.
    if ($LASTEXITCODE -ne 0) { throw "Echec : $quoi (code $LASTEXITCODE)" }
}

if ($Nettoyer) {
    kind delete cluster --name $cluster
    docker image rm avisdarija-api:1 avisdarija-api:2
    docker builder prune -f | Out-Null
    Test-Place 0
    return
}

docker info --format '{{.ServerVersion}}' | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Docker Desktop n'est pas demarre." }
Test-Place 4

# 1. Une image par version du modele : seule la derniere couche (api/model) change,
#    les dependances sont en cache -> la seconde construction prend quelques secondes.
foreach ($v in 1, 2) {
    Invoke-Etape "Image avisdarija-api:$v (modele version $v)" {
        python -m src.promote --exporter $v; Assert-Ok "export du modele $v"
        docker build -f api/Dockerfile -t "avisdarija-api:$v" .; Assert-Ok "docker build :$v"
    }
    Test-Place 2
}
Invoke-Etape "Remettre le modele de production dans api/model" { python -m src.promote --exporter; Assert-Ok "export de la production" }

# 2. Cluster kind (un seul noeud) et chargement des images sans registre
$existe = (kind get clusters 2>$null) -contains $cluster
if (-not $existe) { Invoke-Etape "Cluster kind '$cluster'" { kind create cluster --name $cluster --wait 120s; Assert-Ok "kind create cluster" } }
kubectl config use-context "kind-$cluster" | Out-Null; Assert-Ok "contexte kubectl"   # jamais le cluster d'un autre projet
Invoke-Etape "Chargement des images dans le cluster" { kind load docker-image avisdarija-api:1 avisdarija-api:2 --name $cluster; Assert-Ok "kind load" }
Test-Place 2

# 3. Secret : les cles d'API viennent de api/.env, jamais d'un fichier versionne
$cles = (Get-Content api\.env | Where-Object { $_ -match '^\s*API_KEYS=' }) -replace '^\s*API_KEYS=', ''
Invoke-Etape "Secret avisdarija-cles" {
    kubectl create secret generic avisdarija-cles --from-literal="API_KEYS=$cles" --dry-run=client -o yaml | kubectl apply -f -
    Assert-Ok "secret"
}

# 4. Version 1, puis mise a jour progressive vers la version 2 (aucune coupure : maxUnavailable 0)
Invoke-Etape "Deploiement de la version 1" {
    kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml; Assert-Ok "kubectl apply"
    kubectl rollout status deployment/avisdarija-api --timeout=180s; Assert-Ok "deploiement v1"
}
Invoke-Etape "Mise a jour progressive vers la version 2" {
    kubectl set image deployment/avisdarija-api api=avisdarija-api:2; Assert-Ok "kubectl set image"
    kubectl rollout status deployment/avisdarija-api --timeout=180s; Assert-Ok "mise a jour v2"
    kubectl rollout history deployment/avisdarija-api
    kubectl get pods -l app=avisdarija-api -o wide
}

Write-Host "`nAPI dans le cluster : kubectl port-forward service/avisdarija-api 8011:80"
Write-Host "Retour arriere      : kubectl rollout undo deployment/avisdarija-api"
Write-Host "Tout supprimer      : .\k8s\deployer.ps1 -Nettoyer"
