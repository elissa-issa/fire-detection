from pathlib import Path

from PIL import Image

from app import strings
from app.models.types import Detection


class YoloDetector:
    is_fake: bool = False

    def __init__(self, weights_path: Path) -> None:
        self.weights_path = weights_path

    def predict(self, image: Image.Image) -> list[Detection]:
        raise NotImplementedError(strings.YOLO_NOT_IMPLEMENTED)
