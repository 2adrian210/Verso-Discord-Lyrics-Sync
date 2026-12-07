param([string]$Python = 'python', [string]$InnoCompiler = '')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $projectRoot
try {
    & $Python packaging/make_icon.py
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível gerar o ícone.' }
    & $Python -m PyInstaller --noconfirm packaging/Verso.spec
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível gerar o executável.' }
    if (-not $InnoCompiler) {
        $candidates = @(
            (Join-Path $projectRoot 'build-tools\InnoSetup\ISCC.exe'),
            "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
            "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
        )
        $InnoCompiler = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    }
    if (-not $InnoCompiler) { throw 'Instale Inno Setup 6+ ou informe -InnoCompiler.' }
    $engineOutput = Join-Path $projectRoot 'build\installer-engine'
    New-Item -ItemType Directory -Path $engineOutput -Force | Out-Null
    & $InnoCompiler "/O$engineOutput" packaging/VersoEngine.iss
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível gerar o mecanismo de instalação.' }
    & $Python -m PyInstaller --noconfirm packaging/Installer.spec
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível gerar a interface do instalador.' }
    Compress-Archive -LiteralPath 'dist\Verso' -DestinationPath 'dist\Verso-Windows.zip' -CompressionLevel Fastest -Force
    Write-Output 'Pronto: dist\Verso-Setup-1.4.3.exe e dist\Verso-Windows.zip'
} finally { Pop-Location }
