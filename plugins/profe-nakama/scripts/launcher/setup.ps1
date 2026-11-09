# profe-nakama launcher, Windows setup. pn.cmd (PowerShell, cmd) and pn.sh (Git Bash) call it once, on first
# need, as:  powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File setup.ps1 <data_dir>
# It does what pn.sh does on macOS: installs the pinned uv (uv-pins.txt) into <data_dir>\runtime after checking
# its SHA-256, makes a uv-managed Python venv there with the components, and writes runtime\ready. Without uv it
# falls back to the computer's own Python >= 3.9 with <data_dir>\python-packages. Written for Windows
# PowerShell 5.1 and PowerShell 7; it also runs under pwsh on macOS and Linux, which is how it is tested.
# Exit 0 when runtime\ready was written, 1 otherwise. The caller keeps its output in runtime\setup.log.
param([Parameter(Mandatory = $true)][string]$Data)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$here = $PSScriptRoot
$onWindows = ($env:OS -eq 'Windows_NT')
$rt = Join-Path $Data 'runtime'
$setupEnvironment = Join-Path (Split-Path $here -Parent) 'setup_environment.py'
$key = ([IO.File]::ReadAllText((Join-Path $here 'key.txt'))).Trim()
$pins = @{}
foreach ($line in [IO.File]::ReadAllLines((Join-Path $here 'uv-pins.txt'))) {
    $line = $line.Trim()
    if ($line -eq '' -or $line.StartsWith('#')) { continue }
    $parts = $line -split '\s+', 2
    $pins[$parts[0]] = $parts[1]
}

function Get-VenvPython {
    if ($onWindows) { Join-Path $rt 'venv\Scripts\python.exe' } else { Join-Path $rt 'venv/bin/python' }
}

function Get-StampMode {
    $ready = Join-Path $rt 'ready'
    if (-not (Test-Path -LiteralPath $ready)) { return '' }
    $stamp = ([IO.File]::ReadAllText($ready)).Trim()
    if ($stamp -eq "$key uv" -and (Test-Path -LiteralPath (Get-VenvPython))) { return 'uv' }
    if ($stamp -eq "$key system") { return 'system' }
    return ''
}

function Write-Stamp([string]$mode) {
    [IO.File]::WriteAllText((Join-Path $rt 'ready'), "$key $mode", [Text.Encoding]::ASCII)
}

# Native programs report through their exit code; stderr must never become a terminating error (PowerShell 5.1).
function Invoke-Native([string]$exe, [string[]]$arguments) {
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & $exe @arguments 2>&1 | ForEach-Object { [Console]::Out.WriteLine("$_") }
        return ($LASTEXITCODE -eq 0)
    } catch { [Console]::Out.WriteLine("$_"); return $false }
    finally { $ErrorActionPreference = $previous }
}

function Get-UvAsset {
    if ($onWindows) {
        $arch = $env:PROCESSOR_ARCHITEW6432
        if (-not $arch) { $arch = $env:PROCESSOR_ARCHITECTURE }
        if ($arch -eq 'ARM64') { return 'uv-aarch64-pc-windows-msvc.zip' }
        return 'uv-x86_64-pc-windows-msvc.zip'
    }
    $machine = (uname -m)
    $arch = if ($machine -eq 'arm64' -or $machine -eq 'aarch64') { 'aarch64' } else { 'x86_64' }
    if ((uname -s) -eq 'Darwin') { return "uv-$arch-apple-darwin.tar.gz" }
    return "uv-$arch-unknown-linux-gnu.tar.gz"
}

function Save-Url([string]$url, [string]$path) {
    if ($url.StartsWith('file://')) { Copy-Item -LiteralPath ([Uri]$url).LocalPath -Destination $path; return }
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $path -TimeoutSec 300
}

function Install-WithUv {
    $asset = Get-UvAsset
    $expected = $pins[$asset]
    if (-not $expected) { throw "no pinned checksum for $asset" }
    $dl = Join-Path $rt 'download'
    if (Test-Path -LiteralPath $dl) { Remove-Item -LiteralPath $dl -Recurse -Force }
    New-Item -ItemType Directory -Path $dl | Out-Null
    $archive = Join-Path $dl $asset
    Save-Url "$($pins['base_url'])/$($pins['version'])/$asset" $archive
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash.ToLowerInvariant()
    if ($actual -ne $expected) {
        Remove-Item -LiteralPath $dl -Recurse -Force
        throw "checksum mismatch for ${asset}: $actual"
    }
    if ($asset.EndsWith('.zip')) { Expand-Archive -LiteralPath $archive -DestinationPath $dl -Force }
    elseif (-not (Invoke-Native 'tar' @('-xzf', $archive, '-C', $dl))) { throw 'cannot unpack uv' }
    $name = if ($onWindows) { 'uv.exe' } else { 'uv' }
    $found = Get-ChildItem -LiteralPath $dl -Recurse -File -Filter $name | Select-Object -First 1
    if (-not $found) { throw "no $name in $asset" }
    $uvDir = Join-Path $rt 'uv'
    New-Item -ItemType Directory -Path $uvDir -Force | Out-Null
    $uv = Join-Path $uvDir $name
    Move-Item -LiteralPath $found.FullName -Destination $uv -Force
    if (-not $onWindows) { Invoke-Native 'chmod' @('+x', $uv) | Out-Null }
    Remove-Item -LiteralPath $dl -Recurse -Force
    $env:UV_CACHE_DIR = Join-Path $rt 'cache'
    $env:UV_PYTHON_INSTALL_DIR = Join-Path $rt 'python'
    $env:UV_NO_CONFIG = '1'
    $env:UV_NO_MODIFY_PATH = '1'
    $env:UV_PYTHON_PREFERENCE = 'only-managed'
    $env:UV_PYTHON_DOWNLOADS = 'automatic'
    $venv = Join-Path $rt 'venv'
    if (Test-Path -LiteralPath $venv) { Remove-Item -LiteralPath $venv -Recurse -Force }
    if (-not (Invoke-Native $uv @('venv', '--quiet', '--python', $pins['python'], $venv))) { throw 'uv venv failed' }
    if (-not (Invoke-Native (Get-VenvPython) @($setupEnvironment, '--uv', $uv))) { throw 'components failed' }
    Write-Stamp 'uv'
}

# Same search order as pn.cmd: python, then the py launcher (python3 first outside Windows). The Microsoft
# Store's python.exe stub fails the version check, so it is never chosen.
function Install-WithSystemPython {
    $check = 'import sys; sys.exit(sys.version_info < (3, 9))'
    $deps = Join-Path $Data 'python-packages'
    $candidates = if ($onWindows) { @(@('python'), @('py', '-3')) } else { @(@('python3'), @('python')) }
    foreach ($cand in $candidates) {
        $exe = $cand[0]
        $prefix = @($cand | Select-Object -Skip 1)
        if (-not (Get-Command $exe -CommandType Application -ErrorAction SilentlyContinue)) { continue }
        if (-not (Invoke-Native $exe ($prefix + @('-c', $check)))) { continue }
        if (-not (Invoke-Native $exe ($prefix + @($setupEnvironment, $deps)))) { throw 'components failed' }
        Write-Stamp 'system'
        return
    }
    throw 'no Python 3.9 or newer on this computer'
}

New-Item -ItemType Directory -Path $rt -Force | Out-Null
$lock = Join-Path $rt 'lock'
$waited = 0
while ($true) {
    try { New-Item -ItemType Directory -Path $lock -ErrorAction Stop | Out-Null; break } catch { }
    $item = Get-Item -LiteralPath $lock -ErrorAction SilentlyContinue
    if ($item -and $item.CreationTime -lt (Get-Date).AddMinutes(-20)) {
        Remove-Item -LiteralPath $lock -Force -ErrorAction SilentlyContinue; continue
    }
    if ($waited -ge 1200) { exit 1 }
    Start-Sleep -Seconds 2
    $waited += 2
}
$code = 0
try {
    if ((Get-StampMode) -eq '') {
        $ready = Join-Path $rt 'ready'
        if (Test-Path -LiteralPath $ready) { Remove-Item -LiteralPath $ready -Force }
        Write-Output "== $(Get-Date -Format s) setup $key"
        try { Install-WithUv }
        catch {
            Write-Output "uv setup failed: $_; trying the computer's own Python"
            try { Install-WithSystemPython } catch { Write-Output "fallback failed: $_"; $code = 1 }
        }
    }
} finally {
    Remove-Item -LiteralPath $lock -Force -ErrorAction SilentlyContinue
}
exit $code
