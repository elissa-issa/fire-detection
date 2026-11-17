from typing import Protocol

from PIL import Image

from app.models.types import Classification, Detection, Segmentation


class Detector(Protocol):
    is_fake: bool

    def predict(self, image: Image.Image) -> list[Detection]: ...


class Classifier(Protocol):
    is_fake: bool

    def predict(self, image: Image.Image) -> Classification: ...


class Segmenter(Protocol):
    is_fake: bool

    def predict(self, image: Image.Image, drone_height_m: float | None) -> Segmentation: ...
