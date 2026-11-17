from pathlib import Path

from app.config import Settings
from app.models.loader import load_models


def test_missing_weights_fall_back_to_fakes(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        use_fake_yolo=False,
        use_fake_cnn=False,
        use_fake_unet=False,
        yolo_weights_path=tmp_path / "missing_yolo.pt",
        cnn_weights_path=tmp_path / "missing_cnn.pth",
        unet_weights_path=tmp_path / "missing_unet.pth",
    )
    bundle = load_models(settings)
    assert bundle.status() == {"yolo": "fake", "cnn": "fake", "unet": "fake"}


def test_corrupt_weights_fall_back_to_fake(tmp_path: Path) -> None:
    corrupt = tmp_path / "cnn.pth"
    corrupt.write_bytes(b"not a checkpoint")
    settings = Settings(_env_file=None, use_fake_cnn=False, cnn_weights_path=corrupt)
    assert load_models(settings).classifier.is_fake is True
