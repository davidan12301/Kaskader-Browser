$ErrorActionPreference = 'Stop'
$runtime = (Get-Command python).Source | Split-Path
New-Item -ItemType Directory bundle | Out-Null
Copy-Item "$runtime\python.exe","$runtime\*.dll","$runtime\LICENSE.txt" bundle
Copy-Item "$runtime\DLLs" bundle -Recurse
robocopy "$runtime\Lib" bundle/Lib /E /XD site-packages __pycache__ test idlelib tkinter /NFL /NDL /NJH /NJS
if ($LASTEXITCODE -ge 8) { throw 'Failed to copy Python runtime' }
python -m pip install --no-compile --target bundle/Lib/site-packages -r ecosystem/requirements.txt waitress==3.0.2
if ($LASTEXITCODE) { throw 'Dependency setup failed' }
Set-Content bundle/python312._pth -Value @('.', 'DLLs', 'Lib', 'Lib\site-packages') -Encoding ascii
Copy-Item installer/start.py bundle
foreach ($part in 'ecosystem','launchers') {
    robocopy $part "bundle/$part" *.py *.html *.css *.js *.jpg /E /XD __pycache__ android /NFL /NDL /NJH /NJS
    if ($LASTEXITCODE -ge 8) { throw "Failed to copy $part" }
}
@'
from ecosystem.products import CATALOG
for slug,(name,*_) in CATALOG.items():
    if slug != "browser":
        print(f'Name: "{{group}}\\Kaskader {name}"; Filename: "{{app}}\\python.exe"; Parameters: "start.py {slug}"; WorkingDir: "{{app}}"')
'@ | python - | Set-Content installer/shortcuts.iss -Encoding ascii
if ($LASTEXITCODE) { throw 'Shortcut generation failed' }
$compiler = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (!(Test-Path $compiler)) { choco install innosetup -y --no-progress }
& $compiler installer/suite.iss
if ($LASTEXITCODE) { throw 'Compilation failed' }
