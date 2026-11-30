#!/usr/bin/env python3
"""Pre-flight checks for a built APK — catches the two bugs that shipped once.

    python scripts/verify_apk.py path/to/app-release.apk

1. The launcher activity named in AndroidManifest must exist in the dex files.
   (A Kotlin package with a keyword — `package `in`.opentally.app` — silently
   compiles into the wrong package, and the app force-closes on launch with
   ClassNotFoundException.)
2. Every ABI the APK declares must ship libflutter.so AND libapp.so. Plugin
   .so files from other ABIs make Android advertise support the engine lacks,
   and the app dies on dlopen("libflutter.so").
"""
from __future__ import annotations

import re
import sys
import zipfile


def fail(msg: str) -> None:
    print(f"FAIL  {msg}")
    sys.exit(1)


def main(path: str) -> None:
    apk = zipfile.ZipFile(path)
    names = apk.namelist()

    # ---- 1. launcher activity present in dex -------------------------------
    try:
        manifest = apk.read("AndroidManifest.xml")   # binary XML: match raw bytes
    except KeyError:
        fail("no AndroidManifest.xml in the APK")

    dex_blob = b"".join(apk.read(n) for n in names if re.match(r"classes\d*\.dex$", n))
    candidates = {m.decode() for m in re.findall(rb"L([A-Za-z0-9_/$]+)/MainActivity;", dex_blob)}
    if not candidates:
        fail("no *MainActivity class found in any dex file")

    # The manifest is binary XML; the activity name still appears as a plain
    # string in the pool, so a substring match is enough for this check.
    launched = None
    for cls in candidates:
        dotted = cls.replace("/", ".")
        if dotted.encode() in manifest or dotted.encode("utf-16-le") in manifest:
            launched = dotted
            break
    if launched is None:
        print(f"      dex has: {sorted(candidates)}")
        fail("the manifest does not reference any MainActivity present in the dex")

    print(f"ok    launcher activity in dex: {launched}")

    # ---- 2. ABI consistency ----------------------------------------------
    libs = [n for n in names if n.startswith("lib/") and n.endswith(".so")]
    abis = sorted({n.split("/")[1] for n in libs})
    problems = []
    for abi in abis:
        has_flutter = f"lib/{abi}/libflutter.so" in names
        has_app = f"lib/{abi}/libapp.so" in names
        if not (has_flutter and has_app):
            problems.append(f"{abi} (libflutter={has_flutter}, libapp={has_app})")
    if problems:
        fail("ABIs advertised without a Flutter engine: " + ", ".join(problems))
    print(f"ok    every advertised ABI has an engine: {', '.join(abis)}")

    print("ok    APK passed pre-flight checks")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: verify_apk.py <apk>")
    main(sys.argv[1])
