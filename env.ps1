# Active l'environnement Python des TP (il contient deja tous les outils du projet).
# Usage, depuis le dossier du projet :  . .\env.ps1
# Sur un autre PC : python -m venv .venv ; .venv\Scripts\pip install -r requirements.txt
$venv = 'C:\Users\pc\Desktop\tp-mlops\.venv'
if (-not (Test-Path $venv)) { $venv = Join-Path $PSScriptRoot '.venv' }
$env:VIRTUAL_ENV = $venv
$env:PATH = "$venv\Scripts;$env:PATH"
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'
$env:MLFLOW_DISABLE_AGENT_HINT = '1'   # MLflow 3.16 affiche sinon une astuce a chaque commande
Write-Host "Environnement actif : $venv"
