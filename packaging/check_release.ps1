param([string]$Setup = '')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
if (-not $Setup) { $Setup = Join-Path $projectRoot 'dist\Verso-Setup-1.4.3.exe' }
$qaRoot = Join-Path $projectRoot ('build\release-qa-' + [guid]::NewGuid().ToString('N').Substring(0,8))
$testInstall = Join-Path $qaRoot 'installed'
$testProfile = Join-Path $qaRoot 'profile'
New-Item -ItemType Directory -Path $testProfile -Force | Out-Null
$originalProfile = $env:VERSO_DATA_DIR
$originalToken = $env:DISCORD_TOKEN
$backgroundApp = $null

function Run-Checked([string]$File, [string[]]$Arguments) {
    $process = Start-Process -FilePath $File -ArgumentList $Arguments -WindowStyle Hidden -PassThru
    if (-not $process.WaitForExit(45000)) { throw "A operação não terminou: $File" }
    if ($process.ExitCode -ne 0) { throw "Falha ($($process.ExitCode)): $File" }
}
function Assert-Profile {
    foreach ($name in $hashes.Keys) {
        $file = Join-Path $testProfile $name
        if (-not (Test-Path -LiteralPath $file) -or (Get-FileHash -LiteralPath $file).Hash -ne $hashes[$name]) {
            throw "O perfil de teste foi alterado: $name"
        }
    }
}
try {
    $env:VERSO_DATA_DIR = $testProfile
    $env:DISCORD_TOKEN = ''
    Set-Content -LiteralPath (Join-Path $testProfile 'ui-settings.json') -Value '{"lightweightMode":true,"waveIntensity":35,"stretchIntensity":70,"reflectionIntensity":60}'
    Set-Content -LiteralPath (Join-Path $testProfile 'accounts.json') -Value '{"version":1,"active":"","accounts":[]}'
    Set-Content -LiteralPath (Join-Path $testProfile 'interval.txt') -Value '7'
    $hashes = @{}
    Get-ChildItem -LiteralPath $testProfile -File | ForEach-Object { $hashes[$_.Name] = (Get-FileHash -LiteralPath $_.FullName).Hash }
    $setupArguments = @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',('/DIR="' + $testInstall + '"'))
    Run-Checked $Setup ($setupArguments + ('/LOG="' + (Join-Path $qaRoot 'install.log') + '"'))
    $installedExe = Join-Path $testInstall 'Verso.exe'
    if (-not (Test-Path -LiteralPath (Join-Path $testInstall '_internal\python315.dll'))) { throw 'DLL do Python ausente.' }
    if ((Get-Item -LiteralPath $installedExe).VersionInfo.FileVersion -ne '1.4.3') { throw 'Versão inesperada.' }
    $capture = Join-Path $qaRoot 'installed-settings.png'
    Run-Checked $installedExe @('--capture',('"' + $capture + '"'),'--quit-after-capture','--pane','settings')
    if (-not (Test-Path -LiteralPath $capture)) { throw 'O executável instalado não renderizou a interface.' }
    Assert-Profile
    $backgroundApp = Start-Process -FilePath $installedExe -ArgumentList '--background' -WindowStyle Hidden -PassThru
    Start-Sleep -Milliseconds 1500
    if ($backgroundApp.HasExited) { throw 'O app não permaneceu na bandeja.' }
    Run-Checked $Setup ($setupArguments + ('/LOG="' + (Join-Path $qaRoot 'upgrade.log') + '"'))
    if (-not $backgroundApp.WaitForExit(12000)) { throw 'A atualização não encerrou o app anterior.' }
    Assert-Profile
    $backgroundApp = Start-Process -FilePath $installedExe -ArgumentList '--background' -WindowStyle Hidden -PassThru
    Start-Sleep -Milliseconds 1500
    Run-Checked (Join-Path $testInstall 'unins000.exe') @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',('/LOG="' + (Join-Path $qaRoot 'uninstall.log') + '"'))
    if (-not $backgroundApp.WaitForExit(12000)) { throw 'A desinstalação não encerrou o app.' }
    if (Test-Path -LiteralPath $installedExe) { throw 'O desinstalador deixou o executável instalado.' }
    Assert-Profile
    Write-Output "PASS: instalação completa, interface do EXE, upgrade com bandeja aberta, desinstalação e dados preservados. Evidências: $qaRoot"
} finally {
    if ($backgroundApp -and -not $backgroundApp.HasExited) {
        $candidate = Join-Path $testInstall 'Verso.exe'
        if (Test-Path -LiteralPath $candidate) { Start-Process -FilePath $candidate -ArgumentList '--quit' -WindowStyle Hidden -Wait }
    }
    $env:VERSO_DATA_DIR = $originalProfile
    $env:DISCORD_TOKEN = $originalToken
}
