# FireScope app

Flutter app for the FireScope backend.

- **Analyze**: take or upload a photo and send it to `POST /analyze`.
- **Monitor**: poll `GET /monitor/events` every 3 seconds while monitoring is on and show a notification for each new fire or smoke alert. Feed it with `backend/scripts/simulate_feed.py`.

## Backend URL

The default is `http://127.0.0.1:8000`. Override it with `--dart-define=FIRESCOPE_API_URL=...`.

| Device | Command |
|---|---|
| Android emulator | `flutter run --dart-define=FIRESCOPE_API_URL=http://10.0.2.2:8000` |
| Android phone over USB | `adb reverse tcp:8000 tcp:8000`, then `flutter run` |
| Windows / web | `flutter run -d windows` or `flutter run -d chrome` |

Debug builds allow plain HTTP only to `127.0.0.1` and `10.0.2.2` (`android/app/src/debug/res/xml/debug_network_security.xml`).

On Windows, building with plugins requires Developer Mode (`start ms-settings:developers`).
