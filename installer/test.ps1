$ErrorActionPreference = 'Stop'
$dir = Join-Path $env:RUNNER_TEMP 'Kaskader Install Test'
$setup = Start-Process installer/output/Kaskader-Suite-Test-x64.exe -ArgumentList "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR=`"$dir`"" -PassThru -Wait
if ($setup.ExitCode) { throw 'Installer failed' }
if (!(Test-Path "$dir\Browser\Kaskader.exe")) { throw 'Missing Browser' }
$group = Join-Path ([Environment]::GetFolderPath('Programs')) 'Kaskader Suite Test'
if (@(Get-ChildItem "$group\*.lnk").Count -lt 10) { throw 'Missing shortcuts' }
$server = Start-Process "$dir\python.exe" -ArgumentList 'start.py hub --test' -WorkingDirectory $dir -PassThru -RedirectStandardError "$env:RUNNER_TEMP/errors.log"
try {
    for ($i=0; $i -lt 45; $i++) {
        if ($server.HasExited) { Get-Content "$env:RUNNER_TEMP/errors.log"; throw 'Server stopped' }
        try { $catalogResponse = Invoke-WebRequest http://127.0.0.1:8765/market/ -TimeoutSec 3; break } catch { if ($i -eq 44) { Get-Content "$env:RUNNER_TEMP/errors.log"; throw }; Start-Sleep 1 }
    }
    if ($catalogResponse.Content -notmatch 'Kaskader Market') { throw 'Market unavailable' }
    $center = Invoke-WebRequest http://127.0.0.1:8765/market/install/
    if ($center.Content -notmatch "crypto.subtle.digest") { throw "Package verifier missing" }
    foreach ($path in '/', '/id/', '/apps/ai/', '/apps/market/', '/apps/chat/', '/apps/drive/', '/apps/mail/', '/apps/shorts/') {
        $page = Invoke-WebRequest "http://127.0.0.1:8765$path"
        if ($page.Content -notmatch 'Autentificare') { throw "Authentication missing for $path" }
    }
} finally {
    if (!$server.HasExited) { Stop-Process -Id $server.Id -Force; $server.WaitForExit() }
}
$remove = Start-Process "$dir\unins000.exe" -ArgumentList '/VERYSILENT /NORESTART' -PassThru -Wait
if ($remove.ExitCode -or (Test-Path "$dir\python.exe")) { throw 'Uninstall failed' }
