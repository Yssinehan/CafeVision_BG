<#
Génère le jeu de données synthétique d'un profil. Les données existantes du même profil sont conservées sauf avec -Force.
    .\scripts\generate_data.ps1 -Profile demo
#>
param([ValidateSet('demo', 'medium', 'bigdata')][string]$Profile = 'demo', [switch]$Force, [switch]$Yes)
. "$PSScriptRoot\_common.ps1"
Assert-Setup
if ($Profile -eq 'bigdata' -and -not $Yes) {
    throw 'Le profil bigdata vise environ 21,9 millions de services : plusieurs heures et plusieurs dizaines de Go sur un portable. Ajoutez -Yes pour confirmer.'
}
$options = @('generators.generate_historical_data', '--profile', $Profile); if ($Force) { $options += '--force' }
Invoke-Module @options
