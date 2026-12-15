<#
.SYNOPSIS
  Generates the Android project (if missing), applies Mateen's manifest changes, runs tests and builds an APK.
.PARAMETER Release
  Build a release APK (signed with the debug key - fine for personal testing, not for the Play Store).
.PARAMETER PrepareOnly
  Only generate/patch the Android project and fetch packages; do not build.
#>
param([switch]$Release, [switch]$PrepareOnly)
. "$PSScriptRoot\_common.ps1"
if (-not (Has-Command "flutter")) { Fail "Flutter is not installed or not on PATH. See https://docs.flutter.dev/get-started/install/windows" }
$App = Join-Path $Root "flutter_app"
Push-Location $App
try {
    if (-not (Test-Path (Join-Path $App "android"))) {
        Write-Host "Generating Android platform project (flutter create) ..."
        flutter create . --platforms=android --org org.mateen --project-name mateen
        if ($LASTEXITCODE -ne 0) { Fail "flutter create failed." }
    }
    $manifest = Join-Path $App "android\app\src\main\AndroidManifest.xml"
    if (-not (Test-Path $manifest)) { Fail "AndroidManifest.xml not found at $manifest" }
    $m = [System.IO.File]::ReadAllText($manifest)
    $changed = $false
    if ($m -notmatch "android.permission.RECORD_AUDIO") {
        $perm = "`n    <uses-permission android:name=`"android.permission.RECORD_AUDIO`"/>`n    <uses-permission android:name=`"android.permission.INTERNET`"/>"
        $m = [regex]::Replace($m, "(<manifest[^>]*>)", "`$1$perm", 1)
        $changed = $true
    }
    if ($m -notmatch "networkSecurityConfig") {
        $m = [regex]::Replace($m, "<application", "<application android:networkSecurityConfig=`"@xml/network_security_config`"", 1)
        $changed = $true
    }
    if ($changed) {
        [System.IO.File]::WriteAllText($manifest, $m, (New-Object System.Text.UTF8Encoding $false))
        Write-Host "Patched AndroidManifest.xml (microphone, internet, local-network cleartext)."
    }
    $xmlDir = Join-Path $App "android\app\src\main\res\xml"
    New-Item -ItemType Directory -Force -Path $xmlDir | Out-Null
    Copy-Item (Join-Path $App "platform_overrides\android\network_security_config.xml") $xmlDir -Force

    flutter pub get
    if ($LASTEXITCODE -ne 0) { Fail "flutter pub get failed - see HANDOFF.md (dependency versions were not verified against pub.dev)." }
    if ($PrepareOnly) { return }
    flutter test
    if ($LASTEXITCODE -ne 0) { Fail "Flutter tests failed." }
    if ($Release) { flutter build apk --release } else { flutter build apk --debug }
    if ($LASTEXITCODE -ne 0) { Fail "APK build failed." }
    $kind = "debug"
    if ($Release) { $kind = "release" }
    Write-Host "APK: $App\build\app\outputs\flutter-apk\app-$kind.apk" -ForegroundColor Green
} finally { Pop-Location }
