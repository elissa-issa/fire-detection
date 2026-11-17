# FireScope backend

FastAPI service that runs one image through three stages:

1. **YOLO** detector: fire/smoke boxes. If it finds no boxes, the verdict is `no_fire` and the pipeline stops.
2. **CNN** classifier: whole-image label (`neither`, `smoke`, `fire`, `fire_smoke`). If YOLO found boxes but the CNN says `neither`, the verdict is `possible_false_alarm`.
3. **U-Net** segmenter: runs only if the CNN says `fire`/`fire_smoke` or YOLO found a `fire` box. It returns the burning area as a percentage of the image, plus m² when a drone height is given.

Each model has a real and a fake implementation behind the same interface. The defaults are YOLO fake, CNN real and U-Net fake. If the weights for a real model are missing or fail to load, the server logs a warning and uses the fake instead.

## Setup (Windows, Git Bash)

```bash
cd app/backend
py -3.11 -m venv .venv          # any Python 3.11+ works (3.13 is tested)
source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env            # optional, edit to switch models
```

Put the CNN checkpoint at `weights/cnn_best.pth`.

## Run

```bash
uvicorn app.main:app --reload --port 8000
```

- Interactive docs: http://127.0.0.1:8000/docs
- Health: `curl http://127.0.0.1:8000/health`
- Analyze: `curl -F "file=@path/to/image.jpg" -F "drone_height_m=50" http://127.0.0.1:8000/analyze`

## Tests

```bash
python -m pytest -q
```

The tests run with all models set to fake. `tests/test_cnn_real.py` also loads the real CNN when `weights/cnn_best.pth` exists, and is skipped otherwise.

## Settings (env vars or `.env`)

| Variable | Default | Meaning |
|---|---|---|
| `USE_FAKE_YOLO` / `USE_FAKE_CNN` / `USE_FAKE_UNET` | `true` / `false` / `true` | Choose fake or real per model |
| `YOLO_WEIGHTS_PATH` / `CNN_WEIGHTS_PATH` / `UNET_WEIGHTS_PATH` | `weights/...` | Relative to `app/backend/` |
| `CNN_TTA` | `false` | Average the CNN softmax over the image and its horizontal mirror |
| `CAMERA_HFOV_DEG` / `CAMERA_VFOV_DEG` | `84` / `62` | Camera field of view, used for the m² estimate |
| `MAX_UPLOAD_MB` | `10` | Maximum upload size |
| `CORS_ORIGINS` | `["*"]` | Allowed origins (JSON list) |

## Plugging in the teammate models

- **YOLO**: implement `YoloDetector` in `app/models/yolo.py`. Load the weights in `__init__` and return `list[Detection]` from `predict`.
- **U-Net**: implement `UNetSegmenter` in `app/models/unet.py`. Return a `Segmentation`, using `app.utils.overlay.mask_overlay`, `mask_area_percent` and `app.utils.area.area_m2_from_percent` (the same helpers the fake uses).

Then set `USE_FAKE_YOLO=false` / `USE_FAKE_UNET=false`. Until they are implemented, `/analyze` returns HTTP 501 if a stub is enabled and its weights file exists.

## Layout

```
app/
  main.py         app factory, lifespan model loading, CORS
  routes.py       /analyze and /health
  pipeline.py     orchestration (no FastAPI imports)
  presenter.py    pipeline result -> response schema
  schemas.py      request/response models
  config.py       settings
  strings.py      all user-facing text
  models/         protocols, types, fakes, cnn, yolo, unet, loader
  utils/          area math, image encoding, overlay, box drawing
tests/
weights/          gitignored except .gitkeep
```
