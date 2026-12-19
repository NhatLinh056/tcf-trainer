# Put a "TCF Trainer" shortcut on the desktop that opens the app in its own Edge window.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent

$edge = @(
    "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $edge) { Write-Host 'Microsoft Edge not found: open http://localhost:8080 in any browser.'; exit 0 }

$desktop = [Environment]::GetFolderPath('Desktop')
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut((Join-Path $desktop 'TCF Trainer.lnk'))
$link.TargetPath = $edge
$link.Arguments = '--app=http://localhost:8080 --window-size=1280,860'
$link.IconLocation = (Join-Path $root 'frontend\public\icon.ico')
$link.Description = 'TCF Trainer'
$link.Save()
Write-Host "Shortcut created on the desktop: TCF Trainer"
