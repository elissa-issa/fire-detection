import io
from collections.abc import Iterator

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import Settings
from app.main import create_app


@pytest.fixture
def fake_settings() -> Settings:
    return Settings(
        _env_file=None,
        use_fake_yolo=True,
        use_fake_cnn=True,
        use_fake_unet=True,
        max_upload_mb=1.0,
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
