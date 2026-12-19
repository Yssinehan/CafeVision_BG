# Fonctions communes. Chargé par les autres scripts : . "$PSScriptRoot\_common.ps1"
$ErrorActionPreference = 'Stop'
$Root = Split-Path $PSScriptRoot -Parent
$Ports = [ordered]@{ STREAMLIT_PORT = 8501; AIRFLOW_PORT = 8080; MLFLOW_PORT = 5000; GRAFANA_PORT = 3000; POSTGRES_PORT = 5432; KAFKA_PORT = 9092; CONNECT_PORT = 8083 }

function Write-Step([string]$Text) { Write-Host "`n== $Text" -ForegroundColor Cyan }
function Write-Ok([string]$Text) { Write-Host "  [OK] $Text" -ForegroundColor Green }
function Write-Warn([string]$Text) { Write-Host "  [!]  $Text" -ForegroundColor Yellow }
function Write-Bad([string]$Text) { Write-Host "  [X]  $Text" -ForegroundColor Red }

function Read-DotEnv {
    $values = @{}
    $file = Join-Path $Root '.env'
    if (Test-Path $file) {
        foreach ($line in [IO.File]::ReadAllLines($file)) {
            if ($line -match '^\s*([A-Z0-9_]+)=(.*)$') { $values[$Matches[1]] = $Matches[2].Trim() }
        }
    }
    return $values
}

function Assert-Setup {
    if (-not (Test-Path (Join-Path $Root '.env'))) { throw 'Fichier .env absent : lancez .\scripts\setup.ps1' }
    docker info --format '{{.ServerVersion}}' | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Docker Desktop ne répond pas : démarrez-le puis relancez le script.' }
}

function Invoke-Compose {
    $ErrorActionPreference = 'Continue'  # PowerShell 5.1 : docker écrit sa progression sur stderr, ce n'est pas une erreur
    docker compose --project-directory $Root @args
    if ($LASTEXITCODE -ne 0) { throw "docker compose $args : échec (code $LASTEXITCODE)" }
}

# Exécute un module Python dans un conteneur jetable de l'image du pipeline
function Invoke-Module { Invoke-Compose run --rm -T spark python -m @args }

function Wait-Healthy([string[]]$Services, [int]$TimeoutSeconds = 300) {
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    foreach ($service in $Services) {
        while ($true) {
            $id = docker compose --project-directory $Root --profile full ps -q $service
            $state = if ($id) { docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' $id } else { 'absent' }
            if ($state -eq 'healthy' -or $state -eq 'running') { Write-Ok "$service : prêt"; break }
            if ((Get-Date) -gt $deadline) { throw "$service n'est pas prêt après $TimeoutSeconds s (état : $state). Journal : docker compose logs $service" }
            Start-Sleep -Seconds 3
        }
    }
}

function Test-PortBusy([int]$Port) { [bool](Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue) }

function Show-Urls {
    $e = Read-DotEnv
    Write-Step 'Adresses'
    Write-Host "  Dashboard : http://localhost:$($e.STREAMLIT_PORT)"
    Write-Host "  Airflow   : http://localhost:$($e.AIRFLOW_PORT)   (profil mlops)"
    Write-Host "  MLflow    : http://localhost:$($e.MLFLOW_PORT)   (profil mlops)"
    Write-Host "  Grafana   : http://localhost:$($e.GRAFANA_PORT)   (profil monitoring)"
    Write-Host '  Identifiants Airflow et Grafana : fichier .env (AIRFLOW_ADMIN_*, GRAFANA_ADMIN_*)'
}
