<#
Démarre un profil et attend que ses services soient prêts.
    .\scripts\start.ps1 -Profile core
#>
param([ValidateSet('core', 'processing', 'analytics', 'mlops', 'monitoring', 'full')][string]$Profile = 'core')
. "$PSScriptRoot\_common.ps1"
Assert-Setup
$services = @{
    core = 'postgres', 'kafka', 'connect'; processing = 'postgres', 'kafka', 'connect', 'streaming'; analytics = 'postgres', 'dashboard'
    mlops = 'postgres', 'mlflow', 'airflow'; monitoring = 'postgres', 'grafana'
    full = 'postgres', 'kafka', 'connect', 'mlflow', 'airflow', 'grafana', 'dashboard', 'streaming'
}[$Profile]
Write-Step "Démarrage du profil $Profile"
# Le connecteur Debezium est enregistré par le service connect-init
$up = @($services); if ($services -contains 'connect') { $up += 'connect-init' }
Invoke-Compose --profile full up -d --no-build @up
Wait-Healthy $services
Show-Urls
