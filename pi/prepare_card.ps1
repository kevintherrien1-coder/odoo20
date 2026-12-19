# Met le programme d'écran de salle sur une carte SD qui vient d'être gravée avec
# Raspberry Pi Imager (Raspberry Pi OS Lite 64 bits, avec utilisateur et réseau
# réglés dans Imager). Le Pi s'installe ensuite seul à son premier démarrage.
# Usage : powershell -ExecutionPolicy Bypass -File pi/prepare_card.ps1 [-Adresse https://site]
param(
    [string]$Adresse = '',
    # Partition de démarrage de la carte ; trouvée seule par son nom « bootfs ».
    [string]$Dossier = ''
)
$ErrorActionPreference = 'Stop'

if ($Adresse -and $Adresse -notmatch '^https://\S+$') {
    throw "L'adresse doit commencer par https://"
}
if (-not $Dossier) {
    $cartes = @(Get-Volume | Where-Object { $_.FileSystemLabel -eq 'bootfs' -and $_.DriveLetter })
    if ($cartes.Count -ne 1) {
        throw "Une seule carte « bootfs » attendue, $($cartes.Count) trouvée(s). Retirez puis réinsérez la carte."
    }
    $Dossier = "$($cartes[0].DriveLetter):\"
}
$userData = Join-Path $Dossier 'user-data'
if (-not (Test-Path $userData)) {
    throw "Pas de fichier user-data dans $Dossier : gravez Raspberry Pi OS Lite avec Imager."
}

$cible = Join-Path $Dossier 'room_screen'
New-Item -ItemType Directory -Force $cible | Out-Null
$source = Join-Path $PSScriptRoot 'room_screen'
Get-ChildItem $source -File | Where-Object Name -ne 'test_watcher.py' |
    Copy-Item -Destination $cible -Force
$utf8 = New-Object System.Text.UTF8Encoding($false)
[IO.File]::WriteAllText((Join-Path $cible 'address.txt'), "$Adresse`n", $utf8)

$texte = [IO.File]::ReadAllText($userData, $utf8).Replace("`r`n", "`n")
$commande = '- [bash, /boot/firmware/room_screen/first_boot.sh]'
if (-not $texte.Contains($commande)) {
    if (-not $texte.StartsWith('#cloud-config')) {
        throw "Le fichier user-data n'a pas la forme attendue."
    }
    $lignes = [Collections.Generic.List[string]]($texte.TrimEnd("`n").Split("`n"))
    $debut = -1
    for ($i = 0; $i -lt $lignes.Count; $i++) {
        if ($lignes[$i] -match '^runcmd:') { $debut = $i; break }
    }
    if ($debut -lt 0) {
        $lignes.Add('')
        $lignes.Add('runcmd:')
        $lignes.Add($commande)
    } elseif ($lignes[$debut] -match '^runcmd:\s*(#.*)?$') {
        # Imager a déjà des commandes : la nôtre passe en premier, au même retrait.
        $retrait = ''
        for ($i = $debut + 1; $i -lt $lignes.Count; $i++) {
            if ($lignes[$i] -match '^(\s*)-(\s|$)') { $retrait = $Matches[1]; break }
        }
        $lignes.Insert($debut + 1, "$retrait$commande")
    } else {
        throw "La liste runcmd de user-data n'a pas la forme attendue."
    }
    [IO.File]::WriteAllText($userData, ($lignes -join "`n") + "`n", $utf8)
}
Write-Host "Carte prête ($Dossier). Éjectez-la, mettez-la dans le Pi et branchez-le au réseau."
