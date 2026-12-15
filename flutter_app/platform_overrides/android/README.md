# Android overrides

`scripts/build-android.ps1` generates the Android project with `flutter create` (if missing)
and then applies these changes to `android/app/src/main/AndroidManifest.xml`:

* `<uses-permission android:name="android.permission.RECORD_AUDIO"/>`
* `<uses-permission android:name="android.permission.INTERNET"/>`
* `android:networkSecurityConfig="@xml/network_security_config"` on `<application>`
  (copies `network_security_config.xml` to `android/app/src/main/res/xml/`) — needed because the
  local backend is plain `http://` / `ws://` on your Wi-Fi.

The `record` package needs `minSdkVersion` 23 or higher; Flutter's current default (`flutter.minSdkVersion`)
satisfies this. If the build reports otherwise, set `minSdk = 23` in `android/app/build.gradle(.kts)`.
