from dataclasses import dataclass
from typing import Literal

import numpy as np
import numpy.typing as npt
from PIL import Image

BoxLabel = Literal["fire", "smoke"]
CnnLabel = Literal["neither", "smoke", "fire", "fire_smoke"]
Verdict = Literal["no_fire", "smoke", "fire", "fire_smoke", "possible_false_alarm"]
Severity = Literal["none", "low", "medium", "high"]
ModelKind = Literal["real", "fake"]

CNN_LABELS: tuple[CnnLabel, ...] = ("neither", "smoke", "fire", "fire_smoke")


@dataclass(frozen=True)
class Detection:
    x1: float
    y1: float
    x2: float
    y2: float
    label: BoxLabel
    confidence: float


@dataclass(frozen=True)
class Classification:
    label: CnnLabel
    confidence: float
    probabilities: dict[CnnLabel, float]


@dataclass(frozen=True)
class Segmentation:
    mask: npt.NDArray[np.bool_]
    overlay: Image.Image
    area_percent: float
    area_m2: float | None
    severity: Severity | None = None
