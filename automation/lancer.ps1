# Demarre Node-RED avec le flux du projet (http://127.0.0.1:1880).
# Les variables (API, cle, Prefect, fichier de trafic) viennent de automation/.env.
Get-Content (Join-Path $PSScriptRoot '.env') | Where-Object { $_ -match '^\s*[A-Z_]+=' } | ForEach-Object {
    $nom, $valeur = $_ -split '=', 2
    Set-Item -Path "env:$($nom.Trim())" -Value $valeur.Trim()
}
node-red --userDir $PSScriptRoot --port 1880 flows.json
