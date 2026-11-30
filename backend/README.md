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

## Monitoring (simulated CCTV/drone feed)

- `POST /monitor/frames`: same form as `/analyze` plus an optional `source` (camera name). It runs the pipeline and stores the result as an event. Verdicts `fire`, `smoke` and `fire_smoke` are alerts.
- `GET /monitor/events?after_id=N`: events newer than `N` plus `last_id`. The app polls this endpoint in the Monitor tab and shows a notification for each new alert.
- Events are kept in memory (last `MONITOR_CAPACITY`, default 50) and are lost when the server restarts.

Simulate a feed: send every image in a folder, one every `--interval` seconds, then keep sending images that are copied into the folder.

```bash
python scripts/simulate_feed.py ../test_photos --source drone-1 --interval 3
python scripts/simulate_feed.py ../test_photos --once
```

## Tests

```bash
python -m pytest -q
```

The tests run with all models set to fake. `tests/test_cnn_real.py` also loads the real CNN when `weights/cnn_best.pth` exists, and is skipped otherwise.

## Settings (env vars or `.env`)

| Variable | Default | Meaning |
|---|---|---|
| `USE_FAKE_YOLO` / `USE_FAKE_CNN` / `USE_FAKE_UNET` | `true` / `true` / `true` | Choose fake or real per model |
| `YOLO_WEIGHTS_PATH` / `CNN_WEIGHTS_PATH` / `UNET_WEIGHTS_PATH` | `weights/...` | Relative to `app/backend/` |
| `CNN_TTA` | `false` | Average the CNN softmax over the image and its horizontal mirror |
| `CAMERA_HFOV_DEG` / `CAMERA_VFOV_DEG` | `84` / `62` | Camera field of view, used for the m² estimate |
| `MAX_UPLOAD_MB` | `10` | Maximum upload size |
| `MONITOR_CAPACITY` | `50` | Monitoring events kept in memory |
| `CORS_ORIGINS` | `["*"]` | Allowed origins (JSON list) |

## Model adapters

- **YOLO**: `YoloDetector` loads YOLO26m, validates the class mapping, and predicts at image size 640 and confidence threshold 0.15. Boxes are returned in source-image pixels.
- **U-Net**: `UNetSegmenter` calls the shared `ml/segmentation/segment_fire.py` with `weights/unet_best.pth`. Deploy the shared script alongside the backend in the repository layout. The adapter uses the whole-image fire mask and overlay. With a height, the standalone segmenter selects its drone mode. The backend calculation uses height and the configured horizontal and vertical FOV, while the standalone CLI uses sensor width and focal length.

## Layout

```
app/
  main.py         app factory, lifespan model loading, CORS
  routes.py       /analyze, /health and /monitor/*
  monitor.py      in-memory monitoring event log
  pipeline.py     orchestration (no FastAPI imports)
  presenter.py    pipeline result -> response schema
  schemas.py      request/response models
  config.py       settings
  strings.py      all user-facing text
  models/         protocols, types, fakes, cnn, yolo, unet, loader
  utils/          area math, image encoding, overlay, box drawing
scripts/
  simulate_feed.py  simulated CCTV/drone feed
tests/
weights/          gitignored except .gitkeep
```
