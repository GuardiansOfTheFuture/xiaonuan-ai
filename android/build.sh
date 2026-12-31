#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
bt="${BUILD_TOOLS:-${ANDROID_HOME}/build-tools/35.0.0}"
lib="${ANDROID_JAR:-${ANDROID_HOME}/platforms/android-35/android.jar}"
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
mkdir "$w/classes" "$w/assets"
cp assets/* "$w/assets/"
"$bt/aapt2" compile --dir res -o "$w/res.zip"
flags=()
if [ -z "${KEYSTORE:-}" ]; then flags+=(--rename-manifest-package com.xiaonuan.companion.preview05); fi
"$bt/aapt2" link "${flags[@]}" -o "$w/base.apk" -I "$lib" -A "$w/assets" --manifest AndroidManifest.xml "$w/res.zip"
java -m jdk.compiler/com.sun.tools.javac.Main -encoding UTF-8 -source 8 -target 8 -bootclasspath "$lib:$bt/core-lambda-stubs.jar" -d "$w/classes" src/Home.java
"$bt/d8" --lib "$lib" --min-api 26 --output "$w" "$w"/classes/com/xiaonuan/companion/*.class
python3 -c "import zipfile,sys; w=sys.argv[1]; zipfile.ZipFile(w+'/base.apk','a').write(w+'/classes.dex','classes.dex')" "$w"
"$bt/zipalign" -f -p 4 "$w/base.apk" "$w/app.apk"
if [ -z "${KEYSTORE:-}" ]; then
  KEYSTORE="$w/test.jks"
  export STOREPASS=$(python3 -c 'import secrets;print(secrets.token_hex(24))')
  keytool -genkeypair -keystore "$KEYSTORE" -alias test -storepass:env STOREPASS -keyalg RSA -keysize 3072 -validity 3650 -dname "CN=Xiaonuan Local Test"
fi
"$bt/apksigner" sign --ks "$KEYSTORE" --ks-pass env:STOREPASS --out "${OUT:-xiaonuan.apk}" "$w/app.apk"
"$bt/apksigner" verify --verbose "${OUT:-xiaonuan.apk}"
