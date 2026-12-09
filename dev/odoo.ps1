# Boucle de dev rapide pour Odoo 20 (un seul démarrage par changement).
#
#   powershell -File dev/odoo.ps1 up funeral_room            # arrête 8069, redémarre avec -u funeral_room
#   powershell -File dev/odoo.ps1 up funeral_room,funeral_shop
#   powershell -File dev/odoo.ps1 restart                    # redémarre 8069 sans -u
#   powershell -File dev/odoo.ps1 test funeral_room          # tests sur 8070, le serveur 8069 continue
#   powershell -File dev/odoo.ps1 test funeral_portal -Tags /funeral_portal:TestFamilyPortal   # une seule classe
#   powershell -File dev/odoo.ps1 up funeral_stock -Install    # nouveau module : -i au lieu de -u (marche aussi avec test)
#   powershell -File dev/odoo.ps1 stop
#   powershell -File dev/odoo.ps1 shell dev/seed_demo.py     # exécute un script dans l'odoo shell, en UTF-8
#   powershell -File dev/odoo.ps1 up ofunero_website -Database ofunero -Port 8071
#
# Le serveur tourne en arrière-plan ; journal : dev/odoo-<port>.log (ignoré par git).
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet('up', 'restart', 'test', 'stop', 'shell')]
    [string]$Action,
    [Parameter(Position = 1)]
    [string]$Modules,
    [string]$Database = 'odoo',
    [int]$Port = 8069,
    # test seulement : tags précis au lieu de tout le module, ex. -Tags /funeral_portal:TestFamilyPortal
    [string]$Tags,
    # up / test : installer (-i) un module neuf ; -u ignore un module pas encore installé.
    [switch]$Install
)

$ErrorActionPreference = 'Stop'
$py   = 'C:\Dev\Odoo20\.venv\Scripts\python.exe'
$bin  = 'C:\Dev\Odoo20\odoo-bin'
$conf = 'C:\Dev\Odoo20\odoo.conf'
# Sans ça, Python lit stdin et open() en cp1252 sous Windows : « é » devient « Ã© » en base.
$env:PYTHONUTF8 = '1'

function Get-ListenPid([int]$p) {
    Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique
}

function Stop-Odoo([int]$p) {
    foreach ($procId in (Get-ListenPid $p)) {
        Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
    }
    for ($i = 0; $i -lt 30 -and (Get-ListenPid $p); $i++) { Start-Sleep -Milliseconds 500 }
}

function Get-BaseArgs {
    $a = @($bin, '-c', $conf, '-d', $Database)
    if ($Database -ne 'odoo') { $a += "--db-filter=^$Database$" }
    $a
}

$modFlag = if ($Install) { '-i' } else { '-u' }

if (($Action -in 'up', 'test') -and -not $Modules) { throw "Indique le ou les modules (séparés par des virgules)." }
if ($Action -eq 'shell' -and -not $Modules) { throw "Indique le script à exécuter, ex. dev/seed_demo.py." }

switch ($Action) {
    'stop' { Stop-Odoo $Port; Write-Host "Port $Port libéré."; exit 0 }

    'shell' {
        # Le fichier va tel quel dans stdin (pas de pipeline PowerShell, qui réencoderait le texte).
        $script = (Resolve-Path $Modules).Path
        $shellArgs = @($bin, 'shell') + @(Get-BaseArgs | Select-Object -Skip 1) + @('--no-http')
        $p = Start-Process -FilePath $py -ArgumentList $shellArgs -RedirectStandardInput $script -NoNewWindow -Wait -PassThru
        exit $p.ExitCode
    }

    'test' {
        $tags = if ($Tags) { $Tags } else { ($Modules -split ',' | ForEach-Object { '/' + $_.Trim() }) -join ',' }
        # --dev= (vide) : annule le dev_mode = all de la config, donc pas d'autoreload pendant le -u.
        # Surtout pas --dev=xml : il coupe le cache des gabarits QWeb et chaque requête des tests
        # HTTP prenait ~5 s au lieu de ~0,3 s (ir_qweb.py, _generate_code_uncached).
        # Port 8070 : un navigateur ouvert sur 8069 ne bloque pas les tests.
        & $py @(Get-BaseArgs) --dev= --http-port=8070 $modFlag $Modules --test-enable --test-tags $tags --stop-after-init --log-level=test
        exit $LASTEXITCODE
    }

    default {
        $log = Join-Path $PSScriptRoot "odoo-$Port.log"
        $started = Get-Date
        Stop-Odoo $Port
        $odooArgs = @(Get-BaseArgs) + @('--dev=', "--http-port=$Port", "--logfile=$log")
        if ($Action -eq 'up') { $odooArgs += @($modFlag, $Modules) }
        if (Test-Path $log) { Remove-Item $log -Force }
        $proc = Start-Process -FilePath $py -ArgumentList $odooArgs -WindowStyle Hidden -PassThru

        for ($i = 0; $i -lt 360 -and -not (Get-ListenPid $Port); $i++) {
            if ($proc.HasExited) { break }
            Start-Sleep -Milliseconds 500
        }
        # Le port s'ouvre après le -u : attendre que le chargement soit fini dans le journal.
        for ($i = 0; $i -lt 360 -and (Test-Path $log); $i++) {
            if ($proc.HasExited -or (Select-String -Path $log -Pattern 'Registry loaded in|Modules loaded\.' -Quiet)) { break }
            Start-Sleep -Milliseconds 500
        }
        $secs = [int]((Get-Date) - $started).TotalSeconds

        $problems = @()
        if (Test-Path $log) {
            $problems = Select-String -Path $log -Pattern ' (ERROR|CRITICAL) ' | ForEach-Object { $_.Line }
        }
        if ($proc.HasExited -or -not (Get-ListenPid $Port)) {
            Write-Host "ÉCHEC : le serveur ne tourne pas ($secs s). Fin du journal $log :"
            if (Test-Path $log) { Get-Content $log -Tail 40 }
            exit 1
        }
        if ($problems) {
            Write-Host "Serveur démarré sur http://localhost:$Port en $secs s, AVEC ERREURS (détail : $log) :"
            $problems | Select-Object -First 20
            exit 2
        }
        Write-Host "OK : http://localhost:$Port prêt en $secs s ($Action $Modules)."
        exit 0
    }
}
