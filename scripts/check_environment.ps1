<# Vérifie les prérequis. Ne modifie rien. Code de sortie 1 si un point bloquant est trouvé. #>
. "$PSScriptRoot\_common.ps1"
$blocking = 0
Write-Step 'Système'
$os = Get-CimInstance Win32_OperatingSystem
Write-Ok "$($os.Caption) ($($os.Version))"
$total = [math]::Round($os.TotalVisibleMemorySize / 1MB, 1); $free = [math]::Round($os.FreePhysicalMemory / 1MB, 1)
if ($total -ge 12) { Write-Ok "Mémoire : $total Go, dont $free Go libres" } else { Write-Warn "Mémoire : $total Go. Utilisez les profils Docker un par un." }
$disk = [math]::Round((Get-PSDrive ((Split-Path $Root -Qualifier).TrimEnd(':'))).Free / 1GB, 0)
if ($disk -ge 20) { Write-Ok "Disque libre : $disk Go" } else { Write-Warn "Disque libre : $disk Go (20 Go conseillés)" }

Write-Step 'Docker'
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Bad 'Docker est introuvable : installez Docker Desktop.'; exit 1
}
$info = docker info --format '{{.ServerVersion}}|{{.MemTotal}}|{{.NCPU}}'
if ($LASTEXITCODE -ne 0 -or -not $info) { Write-Bad 'Docker Desktop est arrêté : démarrez-le.'; exit 1 }
$v, $mem, $cpu = $info -split '\|'
Write-Ok "Moteur Docker $v, $cpu processeurs"
$gb = [math]::Round([long]$mem / 1GB, 1)
if ($gb -ge 6.5) { Write-Ok "Mémoire accordée à Docker : $gb Go" } else { Write-Warn "Mémoire accordée à Docker : $gb Go. Le profil full demande environ 7 Go." }
$compose = docker compose version --short
if ($LASTEXITCODE -eq 0) { Write-Ok "Docker Compose $compose" } else { Write-Bad 'Docker Compose est absent'; $blocking++ }

Write-Step 'Projet'
$e = Read-DotEnv
if ($e.Count) { Write-Ok 'Fichier .env présent' } else { Write-Warn 'Fichier .env absent : lancez .\scripts\setup.ps1' }
$project = if ($e.COMPOSE_PROJECT_NAME) { $e.COMPOSE_PROJECT_NAME } else { 'cafevision-bigdata' }
$mine = docker ps --filter "label=com.docker.compose.project=$project" --format '{{.Ports}}'
foreach ($name in $Ports.Keys) {
    $port = if ($e[$name]) { [int]$e[$name] } else { $Ports[$name] }
    if (($mine -join ' ') -match ":$port->") { Write-Ok "Port $port ($name) : utilisé par ce projet" }
    elseif (Test-PortBusy $port) { Write-Bad "Port $port ($name) occupé par un autre programme. Modifiez $name dans .env."; $blocking++ }
    else { Write-Ok "Port $port ($name) : libre" }
}
foreach ($image in 'cafevision-bigdata/pipeline:1.0.0', 'cafevision-bigdata/airflow:1.0.0') {
    if (docker images -q $image) { Write-Ok "Image $image présente" } else { Write-Warn "Image $image à construire : .\scripts\setup.ps1" }
}
if ($blocking) { Write-Bad "$blocking point(s) bloquant(s)"; exit 1 }
Write-Host "`nEnvironnement prêt." -ForegroundColor Green
exit 0
