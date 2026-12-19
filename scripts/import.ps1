# Validate and import the content packs, then generate any missing audio.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)

docker compose exec -T api tcf import /content
if ($LASTEXITCODE -ne 0) { Write-Host 'Import failed: fix the problems listed above, then run this script again.' -ForegroundColor Red; exit 1 }

Write-Host 'Generating audio (the first run can take several minutes)...'
docker compose exec -T api tcf audio build
if ($LASTEXITCODE -ne 0) { exit 1 }
