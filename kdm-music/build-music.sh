#!/usr/bin/env bash
# KDM Music - one-command APK build.
#
#   bash build-music.sh
#
# Installs a private JDK 21 and Android SDK inside this folder if they are missing,
# builds the foss flavour and, if a keystore is present, signs the release APK.
# Needs: curl, unzip, ~6 GB free disk, an internet connection.
set -euo pipefail
cd "$(dirname "$0")"

SDK_DIR="$PWD/.android-sdk"
JDK_DIR="$PWD/.jdk"
BT="$SDK_DIR/build-tools/37.0.0"
KEYSTORE="$PWD/kdm-music-upload.keystore"
KEY_ALIAS="kdm-music"
KEY_PASS="${KDM_KEYSTORE_PASSWORD:-KdmMusic#Store2026}"
CHECK_ONLY="${CHECK_ONLY:-0}"

echo "== KDM Music build =="

# ---------------------------------------------------------------- JDK 21
if [ -x "$JDK_DIR/bin/java" ]; then
  JAVA_HOME="$JDK_DIR"
elif [ -n "${JAVA_HOME:-}" ] && "$JAVA_HOME/bin/java" -version 2>&1 | grep -q 'version "21'; then
  :
else
  echo "-- downloading JDK 21 (Temurin)"
  case "$(uname -s)" in
    Linux)  JDK_URL="https://api.adoptium.net/v3/binary/latest/21/ga/linux/x64/jdk/hotspot/normal/eclipse" ;;
    Darwin) JDK_URL="https://api.adoptium.net/v3/binary/latest/21/ga/mac/x64/jdk/hotspot/normal/eclipse" ;;
    *) echo "Unsupported OS $(uname -s); install JDK 21 yourself and set JAVA_HOME." >&2; exit 1 ;;
  esac
  mkdir -p "$JDK_DIR"
  curl -fsSL "$JDK_URL" -o "$JDK_DIR/jdk.tgz"
  tar xzf "$JDK_DIR/jdk.tgz" -C "$JDK_DIR" --strip-components=1
  rm -f "$JDK_DIR/jdk.tgz"
  JAVA_HOME="$JDK_DIR"
fi
export JAVA_HOME
export PATH="$JAVA_HOME/bin:$PATH"
echo "-- java: $(java -version 2>&1 | head -1)"

# ---------------------------------------------------------------- Android SDK
if [ ! -d "$SDK_DIR/platforms/android-37.1" ] || [ ! -x "$BT/apksigner" ]; then
  echo "-- downloading Android SDK command-line tools"
  case "$(uname -s)" in
    Linux)  CLT="commandlinetools-linux-13114758_latest.zip"; BT_ZIP="build-tools_r37_linux.zip" ;;
    Darwin) CLT="commandlinetools-mac-13114758_latest.zip";   BT_ZIP="build-tools_r37_macosx.zip" ;;
    *) echo "Unsupported OS; install the Android SDK yourself and set ANDROID_HOME." >&2; exit 1 ;;
  esac
  mkdir -p "$SDK_DIR/cmdline-tools"
  curl -fsSL "https://dl.google.com/android/repository/$CLT" -o "$SDK_DIR/cmdline-tools/clt.zip"
  unzip -q -o "$SDK_DIR/cmdline-tools/clt.zip" -d "$SDK_DIR/cmdline-tools"
  rm -f "$SDK_DIR/cmdline-tools/clt.zip"
  rm -rf "$SDK_DIR/cmdline-tools/latest"
  mv "$SDK_DIR/cmdline-tools/cmdline-tools" "$SDK_DIR/cmdline-tools/latest"
  yes | "$SDK_DIR/cmdline-tools/latest/bin/sdkmanager" --sdk_root="$SDK_DIR" --licenses >/dev/null 2>&1 || true
  if ! "$SDK_DIR/cmdline-tools/latest/bin/sdkmanager" --sdk_root="$SDK_DIR" \
      "platform-tools" "platforms;android-37.1" "build-tools;37.0.0" "build-tools;36.0.0"; then
    # Some networks block the SDK repository index; fetch the archives directly.
    echo "-- sdkmanager could not reach Google; downloading the SDK archives directly"
    mkdir -p "$SDK_DIR/platforms" "$SDK_DIR/build-tools"
    curl -fsSL "https://dl.google.com/android/repository/platform-37.1_r01.zip" -o "$SDK_DIR/platform.zip"
    unzip -q -o "$SDK_DIR/platform.zip" -d "$SDK_DIR/platforms" && rm -f "$SDK_DIR/platform.zip"
    for v in 36 37; do
      curl -fsSL "https://dl.google.com/android/repository/build-tools_r${v}_linux.zip" -o "$SDK_DIR/bt$v.zip"
      rm -rf "$SDK_DIR/bt$v" && unzip -q -o "$SDK_DIR/bt$v.zip" -d "$SDK_DIR/bt$v"
      rm -f "$SDK_DIR/bt$v.zip"
      mv "$SDK_DIR"/bt$v/android-* "$SDK_DIR/build-tools/$v.0.0"
      rm -rf "$SDK_DIR/bt$v"
    done
  fi
  mkdir -p "$SDK_DIR/licenses"
  printf '24333f8a63b6825ea9c5514f83c2829b004d1fee\n8933bad161af4178b1185d1a37fbf41ea5269c55\nd56f5187479451eabf01fb78af6dfcb131a6481e\n' > "$SDK_DIR/licenses/android-sdk-license"
  printf '84831b9409646a918e30573bab4c9c91346d8abd\n' > "$SDK_DIR/licenses/android-sdk-preview-license"
fi
export ANDROID_HOME="$SDK_DIR"
export ANDROID_SDK_ROOT="$SDK_DIR"
printf 'sdk.dir=%s\n' "$SDK_DIR" > local.properties
echo "-- sdk: $SDK_DIR"

if [ "$CHECK_ONLY" = "1" ]; then
  echo "-- toolchain ready (CHECK_ONLY=1, not building)"
  exit 0
fi

# ---------------------------------------------------------------- build
chmod +x gradlew 2>/dev/null || true
echo "-- building (first run downloads ~700 MB of dependencies; 10-20 minutes)"
./gradlew :app:assembleFossDebug :app:assembleFossRelease --stacktrace

# ---------------------------------------------------------------- sign release
OUT="app/build/outputs"
UNSIGNED=$(ls "$OUT"/apk/foss/release/*-unsigned.apk 2>/dev/null | head -1 || true)
if [ -n "$UNSIGNED" ] && [ -f "$KEYSTORE" ]; then
  echo "-- signing release APK with kdm-music-upload.keystore"
  "$BT/zipalign" -p -f 4 "$UNSIGNED" "$OUT/KDM-Music-release-aligned.apk"
  "$BT/apksigner" sign \
    --ks "$KEYSTORE" --ks-key-alias "$KEY_ALIAS" \
    --ks-pass "pass:$KEY_PASS" --key-pass "pass:$KEY_PASS" \
    --v1-signing-enabled true --v2-signing-enabled true --v3-signing-enabled true \
    --out "$OUT/KDM-Music-release.apk" "$OUT/KDM-Music-release-aligned.apk"
  rm -f "$OUT/KDM-Music-release-aligned.apk"
fi

echo
echo "== done =="
ls -1 "$OUT"/apk/foss/debug/*.apk 2>/dev/null || true
ls -1 "$OUT"/KDM-Music-release.apk 2>/dev/null || true
