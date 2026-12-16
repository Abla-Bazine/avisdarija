# Rejoue tout le pipeline d'un coup : donnees -> modele -> controles -> promotion -> tests.
#
#   .\run.ps1               pipeline complet (seules les etapes modifiees sont recalculees par DVC)
#   .\run.ps1 -SansTests    sans pytest
#
# Les services (API, site, Prefect, Node-RED...) se lancent a part : voir le README.
param([switch]$SansTests)
Set-Location $PSScriptRoot
. .\env.ps1

function Assert-Ok([string]$quoi) {
    if ($LASTEXITCODE -ne 0) { throw "Echec : $quoi (code $LASTEXITCODE)" }
}

# 1. Donnees brutes : depuis le stockage DVC, sinon telechargement depuis les sources
if (-not (Test-Path data\raw\MDMD.csv) -or -not (Test-Path data\raw\MYC.csv)) {
    Write-Host "`n== Donnees brutes" -ForegroundColor Cyan
    dvc pull data/raw/MDMD.csv.dvc data/raw/MYC.csv.dvc
    if ($LASTEXITCODE -ne 0) { python -m src.download; Assert-Ok "telechargement" }
}

# 2. Pipeline DVC : prepare, orange, train (FLAML + EBM), evaluate, explain (SHAP), fairness
Write-Host "`n== Pipeline DVC" -ForegroundColor Cyan
dvc repro; Assert-Ok "dvc repro"

# 3. Promotion dans le registre MLflow (controles qualite, equite, comparaison a la production)
Write-Host "`n== Promotion" -ForegroundColor Cyan
python -m src.promote; Assert-Ok "promotion"

# 4. Tests (nettoyage du texte, qualite du modele, API)
if (-not $SansTests) {
    Write-Host "`n== Tests" -ForegroundColor Cyan
    python -m pytest -q; Assert-Ok "tests"
}
dvc metrics show reports/metrics.json
