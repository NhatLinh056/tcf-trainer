# One-time setup: build and start the app, download voices, import content, create the shortcut.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)

docker info *> $null
if ($LASTEXITCODE -ne 0) { Write-Host 'Docker Desktop is not running. Start it, then run this script again.' -ForegroundColor Red; exit 1 }

docker compose up -d --build
if ($LASTEXITCODE -ne 0) { exit 1 }

Write-Host 'Waiting for the API...'
$ready = $false
for ($i = 0; $i -lt 60 -and -not $ready; $i++) {
    try { $ready = (Invoke-WebRequest -UseBasicParsing http://localhost:8000/api/health).StatusCode -eq 200 } catch { Start-Sleep -Seconds 2 }
}
if (-not $ready) { Write-Host 'The API did not start. See: docker compose logs api' -ForegroundColor Red; exit 1 }

docker compose exec -T api tcf voices download
& "$PSScriptRoot\import.ps1"
& "$PSScriptRoot\create-shortcut.ps1"
Write-Host 'Done. Open "TCF Trainer" on the desktop, or http://localhost:8080' -ForegroundColor Green
