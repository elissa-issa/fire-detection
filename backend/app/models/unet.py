from pathlib import Path

from PIL import Image

from app import strings
from app.models.types import Segmentation


class UNetSegmenter:
    is_fake: bool = False

    def __init__(self, weights_path: Path, hfov_deg: float, vfov_deg: float) -> None:
        self.weights_path = weights_path
        self.hfov_deg = hfov_deg
        self.vfov_deg = vfov_deg

    def predict(self, image: Image.Image, drone_height_m: float | None) -> Segmentation:
        raise NotImplementedError(strings.UNET_NOT_IMPLEMENTED)
