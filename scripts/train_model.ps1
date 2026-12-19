<# Recalcule les features, entraîne et compare les modèles MLlib, les journalise dans MLflow puis publie les prévisions. #>
. "$PSScriptRoot\_common.ps1"
Assert-Setup
Invoke-Compose --profile full up -d --no-build postgres mlflow
Wait-Healthy 'postgres', 'mlflow'
Invoke-Module processing.pipeline ml
Show-Urls
