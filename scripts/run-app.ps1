<#
.SYNOPSIS
  Runs the Flutter app on a connected Android device / emulator (debug mode).
#>
param([string]$Device = "")
. "$PSScriptRoot\_common.ps1"
if (-not (Has-Command "flutter")) { Fail "Flutter is not installed or not on PATH. See https://docs.flutter.dev/get-started/install/windows" }
& "$PSScriptRoot\build-android.ps1" -PrepareOnly
Push-Location (Join-Path $Root "flutter_app")
try {
    if ($Device -ne "") { flutter run -d $Device } else { flutter run }
} finally { Pop-Location }
