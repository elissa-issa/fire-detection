# FireScope app

Flutter app for the FireScope backend.

- **Analyze**: take or upload a photo and send it to `POST /analyze`.
- **Monitor**: a live dashboard of the cameras in `backend/cameras.json`. Each card plays the camera's MJPEG stream (`GET /monitor/cameras/{id}/stream`) and shows its status. The app polls `GET /monitor/cameras` and `GET /monitor/alerts` every 2 seconds and shows a notification when a camera changes to smoke or fire. Tapping the notification opens that camera. When notifications are unavailable (for example on web), an in-app banner is shown instead. Notifications only arrive while the app is running.

Video is decoded in Dart from the MJPEG stream, so no video plugin is needed. On web the stream is read with `fetch_client`, because the default browser client of `package:http` waits for the whole response.

## Backend URL

The default is `http://127.0.0.1:8000`. Override it with `--dart-define=FIRESCOPE_API_URL=...`.

| Device | Command |
|---|---|
| Android emulator | `flutter run --dart-define=FIRESCOPE_API_URL=http://10.0.2.2:8000` |
| Android phone over USB | `adb reverse tcp:8000 tcp:8000`, then `flutter run` |
| Windows / web | `flutter run -d windows` or `flutter run -d chrome` |

Debug builds allow plain HTTP only to `127.0.0.1` and `10.0.2.2` (`android/app/src/debug/res/xml/debug_network_security.xml`).

On Windows, building with plugins requires Developer Mode (`start ms-settings:developers`).
