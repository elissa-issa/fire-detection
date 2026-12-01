# FireScope

Fire and smoke detection from photos: a FastAPI backend (`backend/`) running YOLO, a CNN and a U-Net, and a Flutter app (`frontend/`).

## Run locally

Commands are for Windows PowerShell, starting from the repo root.

### 1. What you need

- Python 3.11+ (a virtual environment that already has PyTorch is fine)
- [Flutter](https://docs.flutter.dev/get-started/install/windows) 3.47 or newer (`flutter doctor` to check it), plus one of:
  - Chrome: quickest, nothing else to install
  - Android emulator or phone: Android Studio with Android SDK 37, then `flutter doctor --android-licenses`
- Windows Developer Mode, which Flutter plugins need: `start ms-settings:developers`
- Three weight files in `backend/weights/` (not in git, ask the team): `yolo26m_640.pt`, `cnn_best.pth`, `unet_best.pth`

### 2. Set up the backend (once)

Activate your virtual environment first. For an NVIDIA GPU, install the CUDA build of PyTorch before the rest (skip if you have it):

```powershell
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
```

Then:

```powershell
cd backend
pip install -r requirements.txt
Copy-Item .env.example .env
```

`.env` switches on the real models. Without it the backend uses fake ones.

### 3. Start the backend

```powershell
cd backend
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Check it in the browser:

- <http://127.0.0.1:8000/health> must show `"real"` for `yolo`, `cnn` and `unet`. `"fake"` means that weight file is missing or failed to load (see the server log), and the app will refuse the results.
- <http://127.0.0.1:8000/docs> lets you upload a photo to `/analyze`.

`0.0.0.0` makes the server reachable from your network, and it has no login. Use it on a network you trust. For Chrome, the emulator or a USB phone, `--host 127.0.0.1` is enough.

### 4. Start the app

Leave the backend running and open a second terminal:

```powershell
cd frontend
flutter pub get
```

| Device | Command |
|---|---|
| Chrome | `flutter run -d chrome` |
| Android emulator | `flutter run --dart-define=FIRESCOPE_API_URL=http://10.0.2.2:8000` |
| Android phone, USB | `adb reverse tcp:8000 tcp:8000`, then `flutter run` |
| Android phone, same Wi-Fi | `flutter run --dart-define=FIRESCOPE_API_URL=http://<laptop-ip>:8000` |

The backend URL comes from `FIRESCOPE_API_URL` (default `http://127.0.0.1:8000`). Pass your IP on the command line only; do not commit it. If several devices are connected, add `-d <id>` (see `flutter devices`). Phones need USB debugging enabled.

### 5. Phone on Wi-Fi

1. Find the laptop's IP: `ipconfig`, then the IPv4 address under the Wi-Fi adapter.
2. Use a trusted network set to **Private** in Windows (Settings > Network & internet > Wi-Fi > network properties).
3. Allow the port once, in PowerShell as administrator:

   ```powershell
   New-NetFirewallRule -DisplayName "FireScope backend 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow -Profile Private
   ```

4. Open `http://<laptop-ip>:8000/health` in the phone's browser. If it does not load, fix this before trying the app. Public or guest Wi-Fi often blocks devices from reaching each other; use USB instead.

Plain HTTP is allowed in debug builds only.
