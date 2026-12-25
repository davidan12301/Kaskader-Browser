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
    Invoke-BrowserControl 'Sincronizează marcajele'
    $null = Find-BrowserControl 'Combină marcajele'
    Write-Output 'Sync dialog opened.'
} finally {
    if (!$browser.HasExited) { Stop-Process -Id $browser.Id }
}
