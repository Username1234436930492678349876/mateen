<#
.SYNOPSIS
  Creates .venv and installs the Mateen backend. No administrator rights needed.
.PARAMETER Gpu
  Force-install the NVIDIA CUDA 12 / cuDNN 9 runtime wheels (auto-detected via nvidia-smi otherwise).
.PARAMETER NoGpu
  Skip the GPU runtime wheels even if an NVIDIA GPU is present.
.PARAMETER Python
  Python launcher to use (default: "py -3.12", falls back to "python").
.PARAMETER DownloadModel
  Also download the default speech model (~1.6 GB) now.
#>
param([switch]$Gpu, [switch]$NoGpu, [string]$Python = "", [switch]$DownloadModel)
. "$PSScriptRoot\_common.ps1"

Write-Host "== Mateen setup ==" -ForegroundColor Green

# 1. Python
$py = $null
if ($Python -ne "") { $py = $Python }
elseif (Has-Command "py") {
    foreach ($v in @("3.12", "3.13", "3.11", "3.14", "3.10")) {
        $old = $ErrorActionPreference
        $ErrorActionPreference = "Continue"   # a missing version writes to stderr; don't abort on it
        try { & py "-$v" -c "import sys" 2>$null | Out-Null } catch { }
        $ok = ($LASTEXITCODE -eq 0)
        $ErrorActionPreference = $old
        if ($ok) { $py = "py -$v"; break }
    }
}
if (-not $py -and (Has-Command "python")) { $py = "python" }
if (-not $py) { Fail "Python 3.10 or newer not found. Install it from https://www.python.org/downloads/windows/ (tick 'Add to PATH') and re-run." }
$ver = Invoke-Expression "$py -c `"import sys; print('%d.%d' % sys.version_info[:2])`""
Write-Host "Using Python $ver via '$py'"
$parts = $ver.Split(".")
if ([int]$parts[0] -ne 3 -or [int]$parts[1] -lt 10) { Fail "Python >= 3.10 required (found $ver)." }

# 2. venv
if (-not (Test-Path $VenvPy)) {
    Write-Host "Creating virtual environment in .venv ..."
    Invoke-Expression "$py -m venv `"$Venv`""
    if (-not (Test-Path $VenvPy)) { Fail "Could not create the virtual environment." }
}
& $VenvPy -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { Fail "pip upgrade failed." }

# 3. packages
& $VenvPy -m pip install -r (Join-Path $Backend "requirements.txt") -r (Join-Path $Backend "requirements-dev.txt")
if ($LASTEXITCODE -ne 0) { Fail "Installing backend requirements failed (see the pip output above)." }

$wantGpu = $false
if ($Gpu) { $wantGpu = $true }
elseif (-not $NoGpu -and (Has-Command "nvidia-smi")) { $wantGpu = $true; Write-Host "NVIDIA GPU detected (nvidia-smi found)." }
if ($wantGpu) {
    & $VenvPy -m pip install -r (Join-Path $Backend "requirements-gpu.txt")
    if ($LASTEXITCODE -ne 0) { Write-Host "WARNING: GPU runtime wheels failed to install; the backend will fall back to CPU." -ForegroundColor Yellow }
} else {
    Write-Host "No GPU runtime installed - the backend will run on CPU (use -Gpu to force)."
}

# 4. quick self-test (no model needed)
Push-Location $Backend
& $VenvPy -m pytest -q
$rc = $LASTEXITCODE
Pop-Location
if ($rc -ne 0) { Fail "Automated tests failed - see output above." }

if ($DownloadModel) { & "$PSScriptRoot\download-model.ps1" }

Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host "  Download the speech model : scripts\download-model.ps1"
Write-Host "  Start the backend         : scripts\start-backend.ps1     (then open http://127.0.0.1:8765/)"
Write-Host "  For the Android app       : scripts\start-backend.ps1 -Lan"
