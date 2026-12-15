<#
.SYNOPSIS
  Runs every automated test that does not need a microphone:
  backend unit/integration tests, the synthetic alignment evaluation, and Flutter tests (if Flutter is installed).
#>
param([switch]$SkipFlutter)
. "$PSScriptRoot\_common.ps1"
Require-Venv
Push-Location $Backend
& $VenvPy -m pytest -o addopts="" -q
$rc = $LASTEXITCODE
Pop-Location
if ($rc -ne 0) { Fail "Backend tests failed." }

Write-Host "`n== Synthetic alignment evaluation (text-level, no audio) ==" -ForegroundColor Green
New-Item -ItemType Directory -Force -Path (Join-Path $Root "reports") | Out-Null
& $VenvPy (Join-Path $Backend "tools\eval_alignment.py") --trials 400 --seed 7 --asr-noise 0 0.05 |
    Tee-Object -FilePath (Join-Path $Root "reports\eval_alignment.json")

if (-not $SkipFlutter) {
    if (Has-Command "flutter") {
        Push-Location (Join-Path $Root "flutter_app")
        flutter pub get
        if ($LASTEXITCODE -ne 0) { Pop-Location; Fail "flutter pub get failed (see HANDOFF.md: dependency versions)." }
        flutter analyze --no-fatal-infos
        flutter test
        $frc = $LASTEXITCODE
        Pop-Location
        if ($frc -ne 0) { Fail "Flutter tests failed." }
    } else {
        Write-Host "Flutter not installed - skipping Flutter tests." -ForegroundColor Yellow
    }
}
Write-Host "`nAll tests passed." -ForegroundColor Green
