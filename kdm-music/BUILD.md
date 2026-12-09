# KDM Music — build notes

KDM Music is a music-only build of the KDM Tube app (itself a fork of the Flow
open-source YouTube Music/YouTube client). Everything below was changed in source.

## What this app is

- **Package / applicationId:** `com.kdm.ytm`
- **App name:** KDM Music
- **Version:** 1.0.<run> (<run>) — every CI build is numbered by its workflow run
- **Start screen:** the Music tab
- **Bottom navigation:** Music · Search · Library · Downloads (nothing else)
- **Playback:** audio only — video streams are never selected anywhere in the app

## What was removed or changed

| Item | Before | After |
| --- | --- | --- |
| Kotlin package / namespace | `io.github.aedev.flow` | `com.kdm.ytm` |
| applicationId | `com.kdm.playtube` | `com.kdm.ytm` |
| App label (all 36 locales) | KDM Tube | KDM Music |
| Gradle root project | KDM Tube | KDM Music |
| Home (video feed) tab and screen | present | removed; the old route opens the Music tab |
| Shorts tab, player, saved Shorts | present | removed; routes fall back to the Music tab |
| Subscriptions (video) tab | present | removed; route falls back to the Music tab |
| Explore / video categories tab | present | removed; route falls back to the Music tab |
| Video player surfaces | present | audio-only: video tracks are always disabled, no video ladder |
| Settings › Home feed, Taste, Quality, Topics, Profiles, Sync, Diagnostics, Widgets, Wellbeing, Local media | present | removed from the list and the search index |
| Settings › Shorts player, Related videos, Video fullscreen, Song/Video switch | present | removed |
| About | credits, website, GitHub, Reddit, creator, licence links, notices, changelog, donations | name + version + device info only |
| Changelog assets | 12 Flow release-note files | removed |
| CameraX QR scanner (device pairing) | live camera preview + ZXing frame decoding, CAMERA permission | removed; pairing code is typed or pasted |
| Release shrinking | R8 default mode | R8 full mode + optimised resource shrinking |
| Music tab | "Music", music-note icon | **Home**, house icon; the page title is Home too |
| Settings list | Appearance, Language & region, Playback, Content, Integrations, Profiles, Backup, Sync, History, Downloads, Notifications, Network, Wellbeing, Security, About, Diagnostics | Appearance, Language & region, Playback, Music home, Library, Integrations, Backup, History, Downloads, Notifications, Network, Security, About |
| Settings rows | video player appearance, Shorts appearance, picture-in-picture, captions/audio language, comments and SponsorBlock buttons, new-video and Shorts alerts, original titles, Content/Home-feed chips and new-video button | removed |
| Navigation bar order list | offered all eight tabs | offers only Home, Search, Library, Downloads |
| Library | History, Playlists, Watch Later, Liked videos, Liked music, Downloads, Saved Shorts, Local media, Notes, Settings | History, Playlists, Liked music, Downloads, Settings |
| Appearance | video card style, channel-avatar group badges, video card buttons | removed |
| Playback | start videos paused, autoplay related videos, global video loop | removed |
| Downloads | opened on video downloads | opens on music downloads |
| Defaults | floating navigation bar, blur-gradient player background, split transport buttons | full-width standard bar, Default Surface player background, separate transport pills |
| On-disk folders | Download/KDM Tube, Music/KDM Tube | Download/KDMusic, Music/KDMusic |
| Backup files and titles | flow_backup.json, kdm_tube_master_backup.zip, "Master Backup" | KDMusic_backup.json, KDMusic_master_backup.zip, "KDMusic Master Backup" |
| Scrobble client and MP4 encoder tag | KDM Tube | KDMusic |
| Donation prompt | shown after some use | never shown |
| Launcher icon | purple play badge (one artwork shared by 26 icon variants) | orange pinwheel mark, adaptive icon with background + foreground + monochrome layers |
| Launcher icon | purple play badge (one artwork shared by 26 icon variants) | orange pinwheel mark, adaptive icon with background + foreground + monochrome layers |
| Updater | off in the `foss` flavour | unchanged (build `foss`) |

Downloads, playlists, library, lyrics, equaliser, scrobbling, backup, sync,
interface and theme settings are all still there.

## Signing

`kdm-music-upload.jks` in this folder is the permanent release key: alias
`kdm-music`, password `KdmMusic#Store2026` (same for the key), RSA 4096, valid
until 2054. `signingConfigs.release` in `app/build.gradle.kts` picks it up
automatically, so `./gradlew :app:assembleFossRelease` already emits a signed
APK — no separate signing step, locally or in CI. Every build carries the same
certificate, so updates install over each other.

Keep the file safe: losing it means a new key and one uninstall on every device.
Override it with `-PstoreFile=...` / `STORE_PASSWORD` / `KEY_ALIAS` /
`KEY_PASSWORD` if you keep the key somewhere else.

## Build it

Requirements: JDK 21, Android SDK platform 37.1 + build-tools 36.0.0 / 37.0.0,
~8 GB free disk, ~16 GB RAM.

```
cd kdm-music
bash build-music.sh            # Linux / macOS, installs a private JDK+SDK if missing
```

`build-music.sh` builds the debug APK; for the small, shipped artefact build the
release variant (R8 + resource shrinking, ~19 MB instead of ~63 MB) and sign it:

```
./gradlew :app:assembleFossRelease
zipalign -p -f 4 app/build/outputs/apk/foss/release/*universal*-unsigned.apk aligned.apk
apksigner sign --ks kdm-music-upload.jks --ks-key-alias kdm-music \
  --ks-pass pass:'KdmMusic#Store2026' --key-pass pass:'KdmMusic#Store2026' \
  --out KDM-Music-1.0.0.apk aligned.apk
```

Or with your own toolchain:

```
./gradlew :app:assembleFossDebug        # debug-signed APK, installs on any phone
./gradlew :app:assembleFossRelease      # unsigned release APK, sign it yourself
```

Output: `app/build/outputs/apk/foss/debug/app-foss-universal-debug.apk`

`build-music.sh` also signs a release APK if you put `kdm-music-upload.keystore`
next to it.

## Notes

- The `foss` flavour is the one to build: no in-app updater, no Play Services.
- Library names inside the source (e.g. `FlowApp`, `FlowTab`) are internal
  identifiers, invisible to the user; only the user-visible identity changed.
- The app is a derivative of a GPLv3 project, so `License` stays in the tree.
