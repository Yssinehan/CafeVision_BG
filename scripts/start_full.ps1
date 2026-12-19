<#
Démonstration complète plus Airflow et Grafana. Prévoir environ 7 Go accordés à Docker.
    .\scripts\start_full.ps1 [-SkipPipeline]
#>
param([switch]$SkipPipeline)
. "$PSScriptRoot\_common.ps1"
if (-not $SkipPipeline) { & "$PSScriptRoot\start_demo.ps1" } else { Assert-Setup }
Write-Step 'Airflow et Grafana'
Invoke-Compose --profile full up -d --no-build airflow grafana mlflow dashboard
Wait-Healthy 'airflow', 'grafana', 'mlflow', 'dashboard' 600
Show-Urls
Write-Warn 'Avant de lancer le DAG complet, arrêtez le flux continu pour libérer la mémoire : docker compose stop streaming'
