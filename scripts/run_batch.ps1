<#
Exécute le chemin batch de bout en bout. Le modèle est réutilisé s'il existe, sauf avec -Retrain.
    .\scripts\run_batch.ps1 [-Retrain] [-Stage silver]
#>
param([switch]$Retrain, [string]$Stage = 'batch')
. "$PSScriptRoot\_common.ps1"
Assert-Setup
Invoke-Compose --profile full up -d --no-build postgres
Wait-Healthy 'postgres'
$options = @('processing.pipeline', $Stage); if ($Stage -eq 'batch' -and -not $Retrain) { $options += '--no-train' }
Invoke-Module @options
