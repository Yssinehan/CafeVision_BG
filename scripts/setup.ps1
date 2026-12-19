<#
Prépare le projet : crée .env avec des mots de passe aléatoires et des ports libres, puis construit les images.
Un fichier .env existant n'est jamais écrasé.
    .\scripts\setup.ps1 [-SkipBuild]
#>
param([switch]$SkipBuild)
. "$PSScriptRoot\_common.ps1"

function New-Secret {
    $bytes = New-Object byte[] 18
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($bytes); $rng.Dispose()
    return -join ($bytes | ForEach-Object { $_.ToString('x2') })
}

Write-Step 'Configuration'
$target = Join-Path $Root '.env'
if (Test-Path $target) {
    Write-Ok '.env existe déjà : conservé'
} else {
    $lines = foreach ($line in [IO.File]::ReadAllLines((Join-Path $Root '.env.example'))) {
        if ($line -match '^([A-Z0-9_]+)=CHANGE_ME$') { "$($Matches[1])=$(New-Secret)" }
        elseif ($line -match '^([A-Z]+_PORT)=(\d+)$') {
            $port = [int]$Matches[2]; $name = $Matches[1]; $wanted = $port
            while (Test-PortBusy $port) { $port++ }
            if ($port -ne $wanted) { Write-Warn "$name : $wanted est occupé, $port est utilisé" }
            "$name=$port"
        } else { $line }
    }
    [IO.File]::WriteAllLines($target, [string[]]$lines, (New-Object Text.UTF8Encoding($false)))
    Write-Ok '.env créé (mots de passe aléatoires, fichier ignoré par Git)'
}
Assert-Setup
if (-not $SkipBuild) {
    Write-Step 'Images Docker (premier passage : plusieurs minutes et environ 8 Go à télécharger)'
    Invoke-Compose build spark airflow
    Invoke-Compose --profile full pull --ignore-buildable
}
Write-Host "`nInstallation terminée. Étape suivante : .\scripts\start_demo.ps1" -ForegroundColor Green
