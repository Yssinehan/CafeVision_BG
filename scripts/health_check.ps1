<# État réel des services, du connecteur et des données. Code de sortie 1 si un service démarré est en mauvais état. #>
. "$PSScriptRoot\_common.ps1"
Assert-Setup
$e = Read-DotEnv; $bad = 0
Write-Step 'Conteneurs'
$rows = docker compose --project-directory $Root --profile full ps --format '{{.Service}}|{{.Status}}'
if (-not $rows) { Write-Warn 'Aucun service démarré'; exit 0 }
foreach ($row in $rows) {
    $name, $status = $row -split '\|', 2
    if ($status -match 'unhealthy|Restarting') { Write-Bad "$name : $status"; $bad++ } elseif ($status -match 'starting') { Write-Warn "$name : $status" } else { Write-Ok "$name : $status" }
}
$running = $rows | ForEach-Object { ($_ -split '\|')[0] }
Write-Step 'Interfaces'
$urls = [ordered]@{ dashboard = "http://localhost:$($e.STREAMLIT_PORT)/_stcore/health"; mlflow = "http://localhost:$($e.MLFLOW_PORT)/health"; airflow = "http://localhost:$($e.AIRFLOW_PORT)/health"; grafana = "http://localhost:$($e.GRAFANA_PORT)/api/health" }
foreach ($name in $urls.Keys) {
    if ($running -notcontains $name) { Write-Warn "$name : non démarré"; continue }
    try { $code = (Invoke-WebRequest $urls[$name] -UseBasicParsing -TimeoutSec 10).StatusCode; Write-Ok "$name : HTTP $code" } catch { Write-Bad "$name : pas de réponse"; $bad++ }
}
if ($running -contains 'connect') {
    Write-Step 'Debezium'
    try {
        $s = Invoke-RestMethod "http://localhost:$($e.CONNECT_PORT)/connectors/cafevision-pos-connector/status" -TimeoutSec 10
        $states = @($s.connector.state) + @($s.tasks | ForEach-Object { $_.state })
        if (($states | Where-Object { $_ -ne 'RUNNING' })) { Write-Bad "Connecteur : $($states -join ', ')"; $bad++ } else { Write-Ok 'Connecteur et tâche : RUNNING' }
    } catch { Write-Bad 'Connecteur non enregistré'; $bad++ }
}
if ($running -contains 'postgres') {
    Write-Step 'Données publiées'
    $sql = "SELECT served_drinks||' servies, '||billed_drinks||' facturees, '||revenue||' MAD, '||anomalies||' anomalies' FROM gold.gold_kpi_summary WHERE cafe_id='ALL'"
    $user = if ($e.POSTGRES_USER) { $e.POSTGRES_USER } else { 'postgres' }
    $exists = docker compose --project-directory $Root exec -T postgres psql -U $user -d cafevision_analytics -tAc "SELECT to_regclass('gold.gold_kpi_summary') IS NOT NULL"
    if ("$exists".Trim() -eq 't') { Write-Ok (docker compose --project-directory $Root exec -T postgres psql -U $user -d cafevision_analytics -tAc $sql) } else { Write-Warn 'Aucune table Gold publiée : lancez .\scripts\run_batch.ps1' }
}
if ($bad) { exit 1 }
exit 0
