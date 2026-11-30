import base64
import io
from pathlib import Path
from unittest.mock import Mock

import numpy as np
import pytest
from PIL import Image

from app.config import BACKEND_DIR, Settings
from app.models.fakes import FakeClassifier, FakeDetector
from app.models.loader import ModelBundle, load_models
from app.models.types import Detection
from app.models.unet import UNetSegmenter
from app.pipeline import AnalysisPipeline
from app.presenter import build_analyze_response
from app.utils.area import ground_footprint_m2


@pytest.fixture(scope="module")
def real_segmenter() -> UNetSegmenter:
    weights = BACKEND_DIR / "weights" / "unet_best.pth"
    if not weights.is_file():
        pytest.skip("U-Net weights not found")
    return UNetSegmenter(weights, None, None)


def test_real_checkpoint_runs_in_fire_pipeline(real_segmenter: UNetSegmenter) -> None:
    with Image.open(BACKEND_DIR.parent / "test_photos" / "bonfire.png") as source:
        image = source.convert("RGB")
    detector = FakeDetector([Detection(10, 10, 60, 60, "fire", 0.8)])
    classifier = FakeClassifier(label="fire")
    pipeline = AnalysisPipeline(detector, classifier, real_segmenter)
    result = pipeline.run(image)

    assert result.verdict == "fire"
    assert result.segmentation is not None
    mask = result.segmentation.mask
    assert mask.dtype == np.bool_
    assert mask.shape == (image.height, image.width)
    assert 0 < mask.sum() < mask.size
    assert result.segmentation.area_percent == pytest.approx(100 * mask.mean())
    assert result.segmentation.area_m2 is None
    bundle = ModelBundle(detector, classifier, real_segmenter)
    response = build_analyze_response(result, image, None, bundle)
    assert response.models.unet == "real"
    assert response.segmentation is not None
    with Image.open(io.BytesIO(base64.b64decode(response.segmentation.overlay_png_base64))) as overlay:
        assert overlay.size == image.size
        assert np.any(np.asarray(overlay) != np.asarray(image))


def test_empty_mask_is_a_valid_result(
    real_segmenter: UNetSegmenter, sample_image: Image.Image, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        real_segmenter.segmenter, "_run_batch",
        lambda batch: np.zeros((len(batch), 512, 512), dtype=np.float32),
    )
    result = real_segmenter.predict(sample_image, drone_height_m=40)
    assert result.mask.shape == (sample_image.height, sample_image.width)
    assert not result.mask.any()
    assert result.area_percent == 0
    assert result.area_m2 is None
    np.testing.assert_array_equal(result.overlay, sample_image)


def test_calibrated_area_uses_backend_footprint(
    real_segmenter: UNetSegmenter, sample_image: Image.Image, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(real_segmenter, "hfov_deg", 84.0)
    monkeypatch.setattr(real_segmenter, "vfov_deg", 62.0)
    monkeypatch.setattr(
        real_segmenter.segmenter, "_run_batch",
        lambda batch: np.ones((len(batch), 512, 512), dtype=np.float32),
    )
    result = real_segmenter.predict(sample_image, drone_height_m=40)
    assert result.area_percent == 100
    assert result.area_m2 == pytest.approx(ground_footprint_m2(40, 84, 62))


def test_smoke_only_skips_real_adapter(
    real_segmenter: UNetSegmenter, sample_image: Image.Image, monkeypatch: pytest.MonkeyPatch
) -> None:
    predict = Mock(side_effect=AssertionError("U-Net must not run on smoke-only evidence"))
    monkeypatch.setattr(real_segmenter, "predict", predict)
    pipeline = AnalysisPipeline(
        FakeDetector([Detection(10, 10, 60, 60, "smoke", 0.8)]),
        FakeClassifier(label="smoke"),
        real_segmenter,
    )
    result = pipeline.run(sample_image)
    assert result.verdict == "smoke"
    assert result.segmentation is None
    predict.assert_not_called()


def test_incompatible_unet_falls_back_with_warning(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    checkpoint = tmp_path / "invalid.pth"
    checkpoint.write_bytes(b"invalid U-Net checkpoint")
    settings = Settings(
        _env_file=None, use_fake_yolo=True, use_fake_cnn=True,
        use_fake_unet=False, unet_weights_path=checkpoint,
    )
    assert load_models(settings).status()["unet"] == "fake"
    assert "U-Net" in caplog.text
