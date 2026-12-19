<#
Démarre le flux continu puis simule des services et des ventes en direct.
    .\scripts\run_streaming.ps1 -Seconds 180            # simulation de 3 minutes
    .\scripts\run_streaming.ps1 -Gap                    # ajoute 10 boissons servies pour 4 facturées
    .\scripts\run_streaming.ps1 -Once                   # traite les messages en attente puis s'arrête
#>
param([int]$Seconds = 180, [double]$Rate = 30, [switch]$Gap, [switch]$Once)
. "$PSScriptRoot\_common.ps1"
Assert-Setup
Invoke-Compose --profile full up -d --no-build postgres kafka connect connect-init
Wait-Healthy 'postgres', 'kafka', 'connect'
if ($Once) { Invoke-Module processing.streaming.stream_job --mode available; return }
Invoke-Compose --profile full up -d --no-build streaming
Wait-Healthy 'streaming' 600
if ($Gap) { Invoke-Module generators.generate_anomalies --cafe CAFE_001 --served 10 --billed 4 }
Write-Step "Simulation en direct pendant $Seconds s"
Invoke-Module generators.simulate_pos_transactions --both --rate $Rate --duration $Seconds
Write-Ok 'Page « Suivi en temps réel » du dashboard : résultats après un ou deux micro-lots'
