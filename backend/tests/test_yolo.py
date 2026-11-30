import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import numpy as np
import pytest
from PIL import Image

from app.config import Settings
from app.models.loader import load_models
from app.models.types import Detection
from app.models.yolo import YoloDetector


@pytest.fixture
def yolo_model(monkeypatch: pytest.MonkeyPatch) -> Mock:
    model = Mock(task="detect", names={0: "smoke", 1: "fire"})
    monkeypatch.setitem(sys.modules, "ultralytics", SimpleNamespace(YOLO=Mock(return_value=model)))
    return model


@pytest.mark.parametrize("with_boxes", [False, True])
def test_no_detections(yolo_model: Mock, sample_image: Image.Image, with_boxes: bool) -> None:
    boxes = np.empty((0, 6)) if with_boxes else None
    yolo_model.predict.return_value = [SimpleNamespace(boxes=boxes)]
    assert YoloDetector(Path("weights.pt")).predict(sample_image) == []


def test_preserves_source_coordinates_and_labels(yolo_model: Mock) -> None:
    image = Image.new("RGB", (1280, 900))
    boxes = MagicMock()
    boxes.__len__.return_value = 2
    boxes.cpu.return_value = SimpleNamespace(
        xyxy=np.array([[10.5, 20.25, 900.75, 800.5], [700.5, 0.0, 1280.0, 900.0]]),
        conf=np.array([0.75, 0.875]),
        cls=np.array([0.0, 1.0]),
    )
    yolo_model.predict.return_value = [SimpleNamespace(boxes=boxes)]

    assert YoloDetector(Path("weights.pt")).predict(image) == [
        Detection(10.5, 20.25, 900.75, 800.5, "smoke", 0.75),
        Detection(700.5, 0.0, 1280.0, 900.0, "fire", 0.875),
    ]
    yolo_model.predict.assert_called_once_with(image, imgsz=640, conf=0.15, verbose=False, save=False)


def test_incompatible_class_mapping_uses_existing_fake_fallback(
    yolo_model: Mock, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    yolo_model.names = {0: "fire", 1: "smoke"}
    weights = tmp_path / "incompatible.pt"
    weights.touch()

    with pytest.raises(ValueError, match="must map 0 to smoke and 1 to fire"):
        YoloDetector(weights)

    settings = Settings(
        _env_file=None,
        use_fake_yolo=False,
        use_fake_cnn=True,
        use_fake_unet=True,
        yolo_weights_path=weights,
    )
    assert load_models(settings).status() == {"yolo": "fake", "cnn": "fake", "unet": "fake"}
    assert "must map 0 to smoke and 1 to fire" in caplog.text
