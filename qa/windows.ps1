$ErrorActionPreference = 'Stop'
# Run the published controls on their owning STA, even on headless runners.
$dir = (Resolve-Path 'Kaskader-Windows-2.1').Path
$env:KASKADER_TEST_DIR = $dir
$test = @'
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
$dir = $env:KASKADER_TEST_DIR
$assembly = [Reflection.Assembly]::LoadFrom((Join-Path $dir 'Kaskader.dll'))
$type = $assembly.GetType('Kaskader.BrowserWindow', $true)
$profile = New-Item -ItemType Directory -Path (Join-Path $env:RUNNER_TEMP ([guid]::NewGuid().ToString()))
$window = [Activator]::CreateInstance($type, [object[]]@($profile.FullName))
try {
    $window.Show()
    $menu = $type.GetField('menu', [Reflection.BindingFlags]'Instance,NonPublic').GetValue($window)
    if ('Kaskader ID · Marcaje' -notin $menu.Items.Text) { throw 'Missing account menu' }
    $launcher = $menu.Items | Where-Object Text -eq "Aplicații Kaskader"
    if (!$launcher) { throw "Missing launcher" }
    $script:apps = @()
    $check = New-Object System.Windows.Forms.Timer
    $check.Interval = 250
    $check.add_Tick({
        $check.Stop()
        $panel = [System.Windows.Forms.Application]::OpenForms | Where-Object Text -eq "Aplicații Kaskader"
        if ($panel) {
            $script:apps = $panel.Controls[0].Controls.Text
            $panel.Close()
        }
    })
    $check.Start()
    $launcher.PerformClick()
    $check.Dispose()
    foreach ($name in "Hub","Kaskader ID","Browser","Chat","Mail","Drive","Shorts","Market","Marketplace","AI") {
        if ($name -notin $script:apps) { throw "Missing app $name" }
    }
    $sync = $menu.Items | Where-Object Text -eq 'Sincronizează marcajele'
    if (!$sync) { throw 'Missing sync action' }
    $script:verified = $false
    $timer = New-Object System.Windows.Forms.Timer
    $timer.Interval = 250
    $timer.add_Tick({
        $timer.Stop()
        $dialog = [System.Windows.Forms.Application]::OpenForms | Where-Object Text -eq 'Kaskader ID'
        if ($dialog) {
            $script:verified = 'Combină marcajele' -in $dialog.Controls.Text
            $dialog.Close()
        }
    })
    $timer.Start()
    $sync.PerformClick()
    $timer.Dispose()
    if (!$script:verified) { throw 'Sync dialog did not show the merge button' }
    if (!$window.Visible) { throw 'Browser did not return to its home window' }
    Write-Output 'Sync dialog opened and closed.'
} finally {
    $window.Dispose()
}
'@
$test | Set-Content (Join-Path $env:RUNNER_TEMP 'sync-dialog.ps1')
pwsh -NoProfile -STA -File (Join-Path $env:RUNNER_TEMP 'sync-dialog.ps1')
if ($LASTEXITCODE) { throw 'Windows dialog check failed' }
