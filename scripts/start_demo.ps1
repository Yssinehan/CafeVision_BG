<#
Démonstration complète, dans l'ordre qui convient à un portable de 16 Go : un seul traitement Spark à la fois.
Réexécutable sans doublon : la génération, l'ingestion et les écritures Delta sont idempotentes.
    .\scripts\start_demo.ps1 [-Retrain] [-NoStreaming]
#>
param([switch]$Retrain, [switch]$NoStreaming)
. "$PSScriptRoot\_common.ps1"
if (-not (Test-Path (Join-Path $Root '.env')) -or -not (docker images -q cafevision-bigdata/pipeline:1.0.0)) { & "$PSScriptRoot\setup.ps1" }
& "$PSScriptRoot\check_environment.ps1"
if ($LASTEXITCODE -ne 0) { throw 'Prérequis non remplis (voir ci-dessus).' }
$watch = [Diagnostics.Stopwatch]::StartNew()

Write-Step '1/5 Services : PostgreSQL, Kafka, Debezium, MLflow'
Invoke-Compose --profile full up -d --no-build postgres kafka connect connect-init mlflow
Wait-Healthy 'postgres', 'kafka', 'connect', 'mlflow'

Write-Step '2/5 Pipeline batch (données absentes : elles sont générées ; modèle absent : il est entraîné)'
$options = @('processing.pipeline', 'batch'); if (-not $Retrain) { $options += '--no-train' }
Invoke-Compose stop streaming
Invoke-Module @options

Write-Step '3/5 Dashboard'
Invoke-Compose --profile full up -d --no-build dashboard
Wait-Healthy 'dashboard'

if (-not $NoStreaming) {
    Write-Step '4/5 Streaming continu'
    Invoke-Module ingestion.kafka_producer --replay-last-day
    Invoke-Compose --profile full up -d --no-build streaming
    Wait-Healthy 'streaming' 600
}
Write-Step '5/5 Contrôle'
& "$PSScriptRoot\health_check.ps1"
Show-Urls
Write-Host "`nPrêt en $([int]$watch.Elapsed.TotalMinutes) min. Ventes en direct : .\scripts\run_streaming.ps1" -ForegroundColor Green
