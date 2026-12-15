# Mateen Android app (Flutter)

The Android client for Mateen. It renders the word states computed by the Mateen backend
running on a computer on the same trusted Wi-Fi; it does no speech recognition itself.

```powershell
# from the repository root
scripts\start-backend.ps1 -Lan     # prints the LAN address and access token
scripts\build-android.ps1          # generates android/ (flutter create), patches the manifest, tests, builds a debug APK
```

The `android/` folder is generated and not committed; Mateen-specific changes live in
`platform_overrides/android/` and are applied by `scripts/build-android.ps1`.

Development: `flutter pub get`, `flutter analyze`, `flutter test`. UI strings are in
`lib/l10n.dart` (Arabic first, English second). See `../docs/ARCHITECTURE.md`.
