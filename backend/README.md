# FireScope backend

FastAPI service that runs one image through three stages:

1. **YOLO** detector: fire/smoke boxes. If it finds no boxes, the verdict is `no_fire` and the pipeline stops.
2. **CNN** classifier: whole-image label (`neither`, `smoke`, `fire`, `fire_smoke`). If YOLO found boxes but the CNN says `neither`, the verdict is `possible_false_alarm`.
3. **U-Net** segmenter: runs only if the CNN says `fire`/`fire_smoke` or YOLO found a `fire` box. It returns the percentage of image pixels marked as fire. For real U-Net results, `area_m2` is null unless a drone height and both calibrated camera FOV settings are supplied. The estimate assumes a downward-facing camera over flat ground.

Without a `.env` the backend uses fake models. `.env.example` enables all three real models, so copy it to `.env`. If a requested checkpoint is missing or initialization fails, the server logs a warning and uses the fake instead. Check `/health` for the active models. The app refuses results from fake models.

## Setup (Windows, Git Bash)

```bash
cd app/backend
py -3.11 -m venv .venv          # any Python 3.11+ works (3.13 is tested)
source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env            # real models
```

Put the checkpoints in `weights/`: `yolo26m_640.pt`, `cnn_best.pth` (EfficientNet-B0, 320px) and `unet_best.pth`. The requirements install the CPU build of PyTorch. On an NVIDIA GPU, install the CUDA build first, for example `pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128`. All three models use CUDA when it is available.

## Run

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

- Interactive docs: http://127.0.0.1:8000/docs
- Health: `curl http://127.0.0.1:8000/health`
- Analyze: `curl -F "file=@path/to/image.jpg" -F "drone_height_m=50" http://127.0.0.1:8000/analyze`

## Monitoring (live cameras)

The server watches the cameras listed in `cameras.json`. Each camera has its own thread that reads its video at normal speed and loops it, so a video file behaves like a live feed. A single analysis thread takes the latest frame of each camera every `MONITOR_SAMPLE_SECONDS` (default 3 s) and runs the same YOLO → CNN → U-Net pipeline as `/analyze`. Streaming never waits for analysis. The monitor loads its own copy of the models, so it never shares a model with `/analyze` requests.

Status rules per camera:

- Verdicts `fire` and `fire_smoke` count as fire, `smoke` as smoke, `no_fire` and `possible_false_alarm` as safe.
- The status changes only after `MONITOR_CONFIRM_FRAMES` (default 2) analysed frames in a row agree: all safe → `safe`, all fire → `fire`, all fire or smoke → `smoke`.
- An alert is created when the status goes up (safe → smoke, safe → fire, smoke → fire). Within `MONITOR_ALERT_COOLDOWN_SECONDS` (default 120 s) after an alert, the same camera does not alert again unless the status is more severe than the last alert.
- Alerts are kept in memory (last `MONITOR_CAPACITY`) and are lost when the server restarts.

Endpoints:

| Endpoint | Description |
|---|---|
| `GET /monitor/cameras` | `server_time`, active `models`, and per camera: status, `active_alert_id`, `last_detection`, `updated_at`, `online`, `stream_url` |
| `GET /monitor/cameras/{id}` | Same as one camera above, plus `recent_detections` (newest first) |
| `GET /monitor/cameras/{id}/stream` | MJPEG stream (`multipart/x-mixed-replace`) with the latest boxes drawn: fire red, smoke grey, with confidence |
| `GET /monitor/alerts?after_id=N` | Alerts newer than `N`, plus `last_id` and the `unacknowledged` count |
| `POST /monitor/alerts/{id}/ack` | Acknowledge an alert |

Open a stream directly in a browser to check it: http://127.0.0.1:8000/monitor/cameras/CAM-01/stream

### Adding a camera

1. Put the video in `app/test_videos/` (the folder is gitignored). Any format OpenCV can read works (`.mp4`, `.avi`, ...).
2. Add an entry to `cameras.json`:

   ```json
   {"id": "UAV-02", "name": "Drone 2", "type": "drone", "source": "my_video.mp4", "location": "North ridge"}
   ```

   - `id`: letters, digits, `-` and `_` (max 32), unique.
   - `type`: `cctv` or `drone`.
   - `source`: a file name in `app/test_videos/`, an absolute path, or a stream URL such as `rtsp://user:pass@192.168.1.20:554/stream1`. URLs are read live and not looped; if the connection drops the camera reconnects every 5 s.
   - `location`: optional label shown in the app.
3. Restart the server.

## Tests

```bash
python -m pytest -q
```

The tests run with all models set to fake and the camera threads off; the monitor tests use a small clip generated on the fly. `tests/test_cnn_real.py` also loads the real CNN when `weights/cnn_best.pth` exists, and is skipped otherwise.

## Settings (env vars or `.env`)

| Variable | Default | Meaning |
|---|---|---|
| `USE_FAKE_YOLO` / `USE_FAKE_CNN` / `USE_FAKE_UNET` | `true` / `true` / `true` | Choose fake or real per model |
| `YOLO_WEIGHTS_PATH` / `CNN_WEIGHTS_PATH` / `UNET_WEIGHTS_PATH` | `weights/...` | Relative to `app/backend/` |
| `CNN_TTA` | `false` | Average the CNN softmax over the image and its horizontal mirror |
| `CAMERA_HFOV_DEG` / `CAMERA_VFOV_DEG` | `84` / `62` | Camera field of view, used for the m² estimate |
| `MAX_UPLOAD_MB` | `10` | Maximum upload size |
| `MONITOR_ENABLED` | `true` | Start the camera and analysis threads |
| `MONITOR_CAMERAS_PATH` | `cameras.json` | Camera list, relative to `app/backend/` |
| `MONITOR_VIDEOS_DIR` | `../test_videos` | Folder for camera video files, relative to `app/backend/` |
| `MONITOR_SAMPLE_SECONDS` | `3` | Seconds between analysed frames per camera |
| `MONITOR_CONFIRM_FRAMES` | `2` | Consecutive frames needed to change a camera's status |
| `MONITOR_ALERT_COOLDOWN_SECONDS` | `120` | Minimum time between alerts of the same severity per camera |
| `MONITOR_RECENT_DETECTIONS` | `20` | Recent detections kept per camera |
| `MONITOR_CAPACITY` | `50` | Alerts kept in memory |
| `MONITOR_STREAM_MAX_WIDTH` / `MONITOR_STREAM_JPEG_QUALITY` | `640` / `75` | Stream frame size and JPEG quality |
| `CORS_ORIGINS` | `["*"]` | Allowed origins (JSON list) |

## Model adapters

- **YOLO**: `YoloDetector` loads YOLO26m, validates the class mapping, and predicts at image size 640 and confidence threshold 0.15. Boxes are returned in source-image pixels.
- **U-Net**: `UNetSegmenter` calls the shared `ml/segmentation/segment_fire.py` with `weights/unet_best.pth`. Deploy the shared script alongside the backend in the repository layout. The adapter uses the whole-image fire mask and overlay. With a height, the standalone segmenter selects its drone mode. The backend calculation uses height and the configured horizontal and vertical FOV, while the standalone CLI uses sensor width and focal length.

## Layout

```
app/
  main.py         app factory, lifespan model loading, CORS
  routes.py       /analyze, /health and /monitor/*
  monitor.py      camera feeds, MJPEG streaming, background analysis, alert rules
  pipeline.py     orchestration (no FastAPI imports)
  presenter.py    pipeline result -> response schema
  schemas.py      request/response models
  config.py       settings
  strings.py      all user-facing text
  models/         protocols, types, fakes, cnn, yolo, unet, loader
  utils/          area math, image encoding, overlay, box drawing
cameras.json      monitored cameras
tests/
weights/          gitignored except .gitkeep
```
