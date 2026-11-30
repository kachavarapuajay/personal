# Building the binaries

## What ships ready-made

| Artifact | Where | Notes |
| --- | --- | --- |
| `OpenTally-0.1.0-arm64.apk` | attached to this delivery | Release build, arm64 only, 22 MB, installable by sideload |
| `OpenTallyConnector.exe` | build it (below) or via CI | Windows PE binary — must be compiled on Windows |
| `OpenTallyConnector-0.1.0-setup.exe` | CI or `ISCC` on Windows | Inno Setup installer |
| `OpenTallyConnector-0.1.0.msi` | CI or WiX on Windows | MSI package |

The APK was built here and verified with `aapt2 dump badging` and
`apksigner verify`: package `in.opentally.app`, versionName `0.1.0`,
minSdk 23, targetSdk 34, `lib/arm64-v8a/libapp.so` (AOT), signed and zipaligned.

Two things to know about this APK:

* It is **signed with the debug keystore** (`CN=Android Debug`), which is fine for
  sideloading and internal distribution. For the Play Store, create your own
  keystore and set `signingConfigs.release` in `app/android/app/build.gradle`.
* It is **arm64 only** and **unshrunk** (`minifyEnabled false`). That keeps the
  build reproducible on small machines; enable R8 and `--split-per-abi` for a
  store release.

The Windows `.exe`/`.msi` **cannot be cross-compiled** — PyInstaller and WiX emit
PE/Windows-installer binaries and need a Windows host. Use the CI workflow (which
runs on `windows-latest`) or any Windows PC. Both paths are one command.

## Android APK

```bash
cd app
flutter pub get
flutter build apk --release --target-platform android-arm64
# -> build/app/outputs/flutter-apk/app-release.apk
```

Requirements: Flutter 3.24.5 (Dart 3.5.4), JDK 17, Android SDK platform 34 +
build-tools 34.0.0 (and 33.0.1, which AGP 8.1 still asks for).

For every ABI:

```bash
flutter build apk --release --split-per-abi
```

Signing for distribution:

```bash
keytool -genkeypair -v -keystore opentally-release.jks -keyalg RSA \
        -keysize 2048 -validity 10000 -alias opentally
```

then in `app/android/app/build.gradle`:

```groovy
signingConfigs {
    release {
        storeFile file(System.getenv("OPENTALLY_KEYSTORE") ?: "opentally-release.jks")
        storePassword System.getenv("OPENTALLY_STORE_PASSWORD")
        keyAlias "opentally"
        keyPassword System.getenv("OPENTALLY_KEY_PASSWORD")
    }
}
buildTypes { release { signingConfig signingConfigs.release } }
```

## Windows connector: portable exe

On a Windows PC with Python 3.11+:

```powershell
cd connector
powershell -ExecutionPolicy Bypass -File build\build.ps1
# -> connector\dist\OpenTallyConnector.exe   (single file, no console window)
```

`build\opentally-connector.spec` bundles the tray, the LAN server (uvicorn) and
`opentally_core`. Then register it once:

```powershell
.\dist\OpenTallyConnector.exe register --backend https://tally.example.com --setup-key <key>
.\dist\OpenTallyConnector.exe tray
powershell -ExecutionPolicy Bypass -File build\install-task.ps1   # start at login
```

## Windows installer (.exe) and MSI

```powershell
# installer exe (Inno Setup 6)
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\installer.iss

# MSI (WiX 3)
candle.exe -out build\ installer\installer.wxs
light.exe -ext WixUIExtension -out build\OpenTallyConnector-0.1.0.msi installer\installer.wixobj
```

Both scripts expect `dist\OpenTallyConnector.exe` to exist first. The installer
offers a desktop shortcut and an optional "start when I sign in" entry (a HKCU
`Run` value — no admin rights needed).

## CI: build everything on push

`.github/workflows/build.yml` runs three jobs:

1. `test` — backend and connector pytest suites.
2. `apk` — Flutter 3.24.5 + JDK 17 on Ubuntu, uploads `app-release.apk`.
3. `windows-connector` — Python + PyInstaller + Inno Setup + WiX on
   `windows-latest`, uploads the `.exe`, the installer and the `.msi`.

Trigger it from the Actions tab (`workflow_dispatch`) or by pushing a tag.
Artifacts are attached to each run.


## Portable Windows build (no Windows machine required)

If you cannot run PyInstaller or WiX, a portable build can be assembled on any
OS from public pieces — this is how the `OpenTally-Connector-0.1.0-win64.zip`
artifact was produced:

1. Windows CPython from [python-build-standalone](https://github.com/astral-sh/python-build-standalone)
   (`cpython-3.12.x-x86_64-pc-windows-msvc-install_only.tar.gz`) — includes
   tkinter and the VC runtime.
2. `pip download --only-binary=:all: --platform win_amd64 --python-version 3.12
   --implementation cp --abi cp312 -d wheels requests fastapi uvicorn sqlalchemy
   pydantic pystray pillow sniffio colorama`, then unzip every wheel into
   `Lib/site-packages` (mapping `*.data/purelib` and `*.data/platlib`).
3. Copy `opentally_core` and `opentally_connector` into `Lib/site-packages`.
4. Copy `pythonw.exe` to `OpenTallyConnector.exe`, and add a `sitecustomize.py`
   that starts `opentally_connector.cli main(["tray"])` when the exe is launched
   with no arguments (guarded so `-m` and normal Python use are untouched).

It is a folder, not a single file, and the exe is an unsigned copy of
`pythonw.exe` — Windows SmartScreen will warn on first run. The PyInstaller path
above produces the proper single-file, signable `OpenTallyConnector.exe`.


## ABI consistency (important)

A Flutter APK must ship `libflutter.so` **and** `libapp.so` for every ABI it
declares. If a plugin contributes a 32-bit `.so` (for example
`libdatastore_shared_counter.so` from `shared_preferences_android`), Android
starts advertising `armeabi-v7a`/`x86` even though the engine was built for
arm64 only. The APK then installs on those devices and force-closes immediately
on `dlopen("libflutter.so")`.

`app/android/app/build.gradle` therefore pins the ABIs:

```groovy
ndk { abiFilters "arm64-v8a", "armeabi-v7a", "x86_64" }
```

and the build must target the same set:

```bash
flutter build apk --release \
  --target-platform android-arm64,android-arm,android-x64
```

Verify before shipping:

```bash
aapt2 dump badging app-release.apk | grep native-code
unzip -l app-release.apk | grep -E "lib/(arm|x86).*(libflutter|libapp)"
```

Both lists must match. `x86` (32-bit emulators) has no release engine in Flutter,
so it is intentionally excluded.

## Build notes worth knowing

These are real problems this project hit, fixed in the checked-in Gradle files:

* **`flutter` extension is app-only.** Several plugins (`geolocator_android`)
  read `flutter.compileSdkVersion` while their own project is evaluated, which
  fails with *"Could not get unknown property 'flutter'"*. `android/build.gradle`
  injects the same values into every plugin project before evaluation.
* **Plugins pin their own AGP.** `flutter_secure_storage` declares AGP 8.5.1 in
  its buildscript while the project uses 8.1.0. `android/build.gradle` forces a
  single AGP for the whole build (only the `gradle` artifact — forcing every
  `com.android.tools.build` coordinate breaks `aapt2-proto`).
* **Memory.** An Android build needs ~2.5 GB. `android/gradle.properties` keeps
  the heap at 2 GB and disables Jetifier. On a 2 GB machine the AOT snapshotter
  and R8 will fail; build on a machine with 8 GB.
* **`compileSdk`.** Platform 34 and build-tools 34.0.0 are used; AGP 8.1 also
  wants build-tools 33.0.1 for `lintVitalRelease`, so install both if you run
  lint.
