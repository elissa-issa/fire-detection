import hashlib
from collections.abc import Sequence

import numpy as np
from PIL import Image

from app.models.types import CNN_LABELS, BoxLabel, Classification, CnnLabel, Detection, Segmentation
from app.utils.area import area_m2_from_percent
from app.utils.overlay import mask_area_percent, mask_overlay

BOX_LABELS: tuple[BoxLabel, ...] = ("fire", "smoke")


def image_rng(image: Image.Image, salt: str) -> np.random.Generator:
    digest = hashlib.sha256(image.tobytes() + salt.encode("utf-8")).digest()
    return np.random.default_rng(int.from_bytes(digest[:8], "big"))


class FakeDetector:
    is_fake: bool = True

    def __init__(self, detections: Sequence[Detection] | None = None) -> None:
        self._detections = list(detections) if detections is not None else None

    def predict(self, image: Image.Image) -> list[Detection]:
        if self._detections is not None:
            return list(self._detections)
        rng = image_rng(image, "yolo")
        width, height = image.size
        count = int(rng.choice([0, 1, 2, 3], p=[0.2, 0.35, 0.3, 0.15]))
        return [self._random_box(rng, width, height) for _ in range(count)]

    @staticmethod
    def _random_box(rng: np.random.Generator, width: int, height: int) -> Detection:
        box_w = float(rng.uniform(0.12, 0.4)) * width
        box_h = float(rng.uniform(0.12, 0.4)) * height
        x1 = float(rng.uniform(0, width - box_w))
        y1 = float(rng.uniform(0, height - box_h))
        return Detection(
            x1=round(x1, 1),
            y1=round(y1, 1),
            x2=round(x1 + box_w, 1),
            y2=round(y1 + box_h, 1),
            label=BOX_LABELS[int(rng.integers(len(BOX_LABELS)))],
            confidence=round(float(rng.uniform(0.45, 0.95)), 3),
        )


class FakeClassifier:
    is_fake: bool = True

    def __init__(self, label: CnnLabel | None = None, confidence: float = 0.9) -> None:
        self._label = label
        self._confidence = confidence

    def predict(self, image: Image.Image) -> Classification:
        rng = image_rng(image, "cnn")
        if self._label is not None:
            label, confidence = self._label, self._confidence
        else:
            label = CNN_LABELS[int(rng.choice(len(CNN_LABELS), p=[0.15, 0.25, 0.25, 0.35]))]
            confidence = round(float(rng.uniform(0.6, 0.97)), 4)
        others = [name for name in CNN_LABELS if name != label]
        shares = rng.dirichlet(np.ones(len(others))) * (1.0 - confidence)
        probabilities: dict[CnnLabel, float] = {name: round(float(share), 4) for name, share in zip(others, shares)}
        probabilities[label] = confidence
        return Classification(label=label, confidence=confidence, probabilities=probabilities)


class FakeSegmenter:
    is_fake: bool = True

    def __init__(self, hfov_deg: float, vfov_deg: float) -> None:
        self._hfov_deg = hfov_deg
        self._vfov_deg = vfov_deg

    def predict(self, image: Image.Image, drone_height_m: float | None) -> Segmentation:
        rng = image_rng(image, "unet")
        width, height = image.size
        rows, cols = np.ogrid[0:height, 0:width]
        center_x = rng.uniform(0.25, 0.75) * width
        center_y = rng.uniform(0.25, 0.75) * height
        field = np.zeros((height, width), dtype=np.float32)
        for _ in range(int(rng.integers(3, 6))):
            blob_x = center_x + rng.normal(0, 0.08) * width
            blob_y = center_y + rng.normal(0, 0.08) * height
            sigma_x = rng.uniform(0.04, 0.12) * width
            sigma_y = rng.uniform(0.04, 0.12) * height
            field += np.exp(-(((cols - blob_x) / sigma_x) ** 2 + ((rows - blob_y) / sigma_y) ** 2) / 2.0).astype(np.float32)
        mask = field > 0.5
        area_percent = round(mask_area_percent(mask), 3)
        area_m2 = area_m2_from_percent(area_percent, drone_height_m, self._hfov_deg, self._vfov_deg)
        return Segmentation(
            mask=mask,
            overlay=mask_overlay(image, mask),
            area_percent=area_percent,
            area_m2=round(area_m2, 2) if area_m2 is not None else None,
        )
