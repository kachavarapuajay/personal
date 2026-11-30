# OpenTally — Android app

Flutter client for the OpenTally backend (server mode) or the connector's LAN
server (office mode). Both speak the same `/api/v1` API, so the only difference
is the address and how you sign in.

## Run it

```bash
flutter pub get
flutter run
```

Android platform files are included. If you are on a different Flutter version,
run `flutter create --platforms=android .` once and keep the `lib/` folder —
then re-apply the two things that matter:

* `INTERNET` + location permissions in `android/app/src/main/AndroidManifest.xml`
* `android/app/src/main/res/xml/network_security_config.xml`, which allows plain
  HTTP only to LAN addresses (the connector runs on `http://<pc-ip>:9100`)

## Build a release APK

```bash
flutter build apk --release --dart-define=APP_VERSION=0.1.0
```

The generated APK is at `build/app/outputs/flutter-apk/app-release.apk`.

## Sign in

* **Server mode** — server URL (`https://tally.example.com`), email, password.
* **Office LAN** — connector address (`http://192.168.1.10:9100`) and the LAN PIN
  shown in the connector's Settings window.

## Screens

| Tab | What it does |
| --- | --- |
| Home | Sales, purchase, receivable, payable, cash/bank, orders; monthly trend; top customers and items; period picker |
| Money | Receivables and payables with ageing buckets, open bills, one-tap WhatsApp/email/SMS reminders |
| Parties | Searchable party list, party 360 (balance, ageing, last sale, avg payment days, top items, visits) |
| Reports | Sales/purchase analysis, stock, GST, daybook, entries, visits, inactive customers |
| More | New entry (order/invoice/receipt/payment/ledger), queued entries, settings, sign out |

## Structure

```
lib/
  core/       api client, session state, formatting
  models/     JSON models for every endpoint
  screens/    one file per screen
  widgets/    KPI card, section card, bar chart, empty/error states
```
