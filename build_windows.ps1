$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
& $python -m PyInstaller --noconfirm --clean --onefile --windowed `
    --specpath build `
    --name BetAssist `
    (Join-Path $root "app.py")
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed while building BetAssist.exe."
}

& $python -m PyInstaller --noconfirm --clean --onefile --console `
    --specpath build `
    --name BetAssistLicense `
    (Join-Path $root "licensing.py")
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed while building BetAssistLicense.exe."
}

$compilerCandidates = @(
    (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
    (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe"),
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
)
$compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($compiler) {
    $compilerPath = $compiler.Source
} else {
    $compilerPath = $compilerCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $compilerPath) {
    throw "Inno Setup 6 is required to create the setup installer. Install it, then rerun this script."
}

& $compilerPath (Join-Path $root "setup.iss")
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup failed while compiling Bet-Assist-Setup.exe."
}
