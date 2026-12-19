<#
Arrête les services de ce projet. Les données sont toujours conservées.
    .\scripts\stop.ps1 [-RemoveContainers]
#>
param([switch]$RemoveContainers)
. "$PSScriptRoot\_common.ps1"
if ($RemoveContainers) { Invoke-Compose --profile full down } else { Invoke-Compose --profile full stop }
Write-Ok 'Services arrêtés. Volumes et données conservés.'
