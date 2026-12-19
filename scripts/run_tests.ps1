<#
Exécute Pytest dans l'image du pipeline et conserve la sortie réelle dans reports\tests.
    .\scripts\run_tests.ps1 -Suite unit          # sans service, lakehouse temporaire
    .\scripts\run_tests.ps1 -Suite integration   # profil core démarré
#>
param([ValidateSet('unit', 'integration', 'all')][string]$Suite = 'unit')
. "$PSScriptRoot\_common.ps1"
Assert-Setup
New-Item -ItemType Directory -Force (Join-Path $Root 'reports\tests') | Out-Null
$failed = 0
$ErrorActionPreference = 'Continue'  # la sortie d'erreur de docker n'est pas un échec : on contrôle le code de retour
foreach ($s in $(if ($Suite -eq 'all') { 'unit', 'integration' } else { $Suite })) {
    Write-Step "Tests : $s"
    if ($s -eq 'integration') {
        Invoke-Compose --profile full up -d --no-build postgres kafka connect connect-init dashboard
        Wait-Healthy 'postgres', 'kafka', 'connect', 'dashboard'
        # Image Airflow : elle contient aussi tout l'environnement du pipeline, ce qui permet de tester l'import des DAG
        docker compose --project-directory $Root --profile full run --rm -T --no-deps airflow python -m pytest -v tests/integration "--junitxml=reports/tests/$s.xml" | Tee-Object -Variable lines
    } else {
        docker run --rm -e LAKE_ROOT=/tmp/lake -e SPARK_LOW_LATENCY=1 -e SPARK_DRIVER_MEMORY=1200m -v "${Root}:/app" cafevision-bigdata/pipeline:1.0.0 python -m pytest -v tests/unit "--junitxml=reports/tests/$s.xml" | Tee-Object -Variable lines
    }
    if ($LASTEXITCODE -ne 0) { $failed++ }
    [IO.File]::WriteAllLines((Join-Path $Root "reports\tests\$s.txt"), [string[]]$lines)
}
if ($failed) { Write-Bad "$failed suite(s) en échec : voir reports\tests"; exit 1 }
Write-Ok 'Tous les tests demandés ont réussi'
