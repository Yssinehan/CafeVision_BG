<#
Contrôle tout Bronze avec Great Expectations. -Demo ajoute la démonstration sur des lignes volontairement incorrectes.
    .\scripts\run_quality.ps1 [-Demo]
#>
param([switch]$Demo)
. "$PSScriptRoot\_common.ps1"
Assert-Setup
Invoke-Compose --profile full up -d --no-build postgres
Wait-Healthy 'postgres'
if ($Demo) { Invoke-Module quality.demo_invalid_data }
Invoke-Module processing.pipeline quality_audit
Write-Ok 'Rapports HTML : quality\reports'
