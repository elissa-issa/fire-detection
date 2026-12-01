import io
import json
from collections.abc import Iterator
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import Settings
from app.main import create_app

CLIP_SIZE = (64, 48)
CLIP_FRAMES = 6
CLIP_FPS = 10.0


@pytest.fixture
def sample_clip(tmp_path: Path) -> Path:
    path = tmp_path / "videos" / "clip.avi"
    path.parent.mkdir()
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter.fourcc(*"MJPG"), CLIP_FPS, CLIP_SIZE)
    rng = np.random.default_rng(3)
    for _ in range(CLIP_FRAMES):
        writer.write(rng.integers(0, 256, size=(CLIP_SIZE[1], CLIP_SIZE[0], 3), dtype=np.uint8))
    writer.release()
    return path


@pytest.fixture
def cameras_path(tmp_path: Path, sample_clip: Path) -> Path:
    path = tmp_path / "cameras.json"
    cameras = [
        {"id": "CAM-01", "name": "Forest Camera 1", "type": "cctv", "source": sample_clip.name},
        {"id": "UAV-01", "name": "Drone 1", "type": "drone", "source": sample_clip.name, "location": "Ridge"},
    ]
    path.write_text(json.dumps(cameras), encoding="utf-8")
    return path


@pytest.fixture
def fake_settings(cameras_path: Path, sample_clip: Path) -> Settings:
    return Settings(
        _env_file=None,
        use_fake_yolo=True,
        use_fake_cnn=True,
        use_fake_unet=True,
        max_upload_mb=1.0,
        monitor_enabled=False,
        monitor_cameras_path=cameras_path,
        monitor_videos_dir=sample_clip.parent,
    )


@pytest.fixture
def sample_image() -> Image.Image:
    rng = np.random.default_rng(7)
    pixels = rng.integers(0, 256, size=(120, 160, 3), dtype=np.uint8)
    return Image.fromarray(pixels, mode="RGB")


@pytest.fixture
def sample_png_bytes(sample_image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    sample_image.save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture
def client(fake_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(fake_settings)) as test_client:
        yield test_client
