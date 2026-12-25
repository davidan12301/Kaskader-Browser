$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$browser = Start-Process -FilePath (Resolve-Path 'Kaskader-Windows-2.1/Kaskader.exe') -PassThru
function Find-BrowserControl([string]$name) {
    $condition = [System.Windows.Automation.AndCondition]::new(
        [System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::ProcessIdProperty, $browser.Id),
        [System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::NameProperty, $name))
    for ($i=0; $i -lt 20; $i++) {
        $item = [System.Windows.Automation.AutomationElement]::RootElement.FindFirst(
            [System.Windows.Automation.TreeScope]::Descendants, $condition)
        if ($item) { return $item }
        Start-Sleep -Milliseconds 500
    }
    throw "Missing control $name"
}
function Invoke-BrowserControl([string]$name) {
    $item = Find-BrowserControl $name
    $item.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
}
try {
    Invoke-BrowserControl '⋮'
    $null = Find-BrowserControl 'Kaskader ID · Marcaje'
    # ShowDialog blocks Invoke until the modal closes. Inspect it from the main runspace.
    $menu = Find-BrowserControl 'Sincronizează marcajele'
    $pattern = $menu.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
    $activation = Start-ThreadJob -ArgumentList $pattern -ScriptBlock {
        param($action)
        $action.Invoke()
    }
    $null = Find-BrowserControl 'Combină marcajele'
    $dialog = Find-BrowserControl 'Kaskader ID'
    $dialog.GetCurrentPattern([System.Windows.Automation.WindowPattern]::Pattern).Close()
    if (!(Wait-Job $activation -Timeout 10)) { throw 'Dialog did not close' }
    Receive-Job $activation -ErrorAction Stop
    $null = Find-BrowserControl '⋮'
    Write-Output 'Sync dialog opened and closed.'
} finally {
    if (!$browser.HasExited) { Stop-Process -Id $browser.Id }
}
