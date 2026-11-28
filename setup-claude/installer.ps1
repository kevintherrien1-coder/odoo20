# Installe la configuration Claude Code du projet dans .claude\
# Utilisation (depuis PowerShell) :
#   powershell -ExecutionPolicy Bypass -File C:\Dev\custom-addons\odoo20\setup-claude\installer.ps1

$ErrorActionPreference = 'Stop'

$repo      = Split-Path -Parent $PSScriptRoot          # C:\Dev\custom-addons\odoo20
$odooSkills = 'C:\Dev\Odoo20\skills'
$claudeDir = Join-Path $repo '.claude'

if (-not (Test-Path $odooSkills)) {
    throw "Skills Odoo introuvables : $odooSkills"
}

New-Item -ItemType Directory -Force -Path (Join-Path $claudeDir 'skills')   | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $claudeDir 'commands') | Out-Null

# 1. Skills officiels d'Odoo 20 (les 5 vont ensemble : ils se référencent entre eux)
Get-ChildItem -Path $odooSkills -Directory -Filter 'odoo-*' | ForEach-Object {
    Copy-Item -Path $_.FullName -Destination (Join-Path $claudeDir 'skills') -Recurse -Force
    Write-Host "Skill installé : $($_.Name)"
}

# 2. Commandes du projet (/audit, /etape, /maj-module, /tester-module)
Copy-Item -Path (Join-Path $PSScriptRoot 'commands\*.md') -Destination (Join-Path $claudeDir 'commands') -Force
Write-Host 'Commandes installées : audit, etape, maj-module, tester-module'

# 3. Réglages partagés (on n'écrase pas un fichier existant)
$settings = Join-Path $claudeDir 'settings.json'
if (Test-Path $settings) {
    Write-Host "settings.json existe déjà : conservé. Compare avec setup-claude\settings.json si besoin."
} else {
    Copy-Item -Path (Join-Path $PSScriptRoot 'settings.json') -Destination $settings
    Write-Host 'settings.json installé'
}

Write-Host ''
Write-Host 'Terminé. Lance « claude » dans' $repo 'puis tape /skills pour vérifier.'
