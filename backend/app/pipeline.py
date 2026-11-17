import time
from collections.abc import Sequence
from dataclasses import dataclass

from PIL import Image

from app.models.protocols import Classifier, Detector, Segmenter
from app.models.types import Classification, Detection, Segmentation, Verdict
from app.utils.drawing import draw_detections

FIRE_CLASSES: frozenset[str] = frozenset({"fire", "fire_smoke"})
SMOKE_CLASSES: frozenset[str] = frozenset({"smoke", "fire_smoke"})


@dataclass(frozen=True)
class StageTimings:
    yolo_ms: float
    cnn_ms: float | None
    unet_ms: float | None
    total_ms: float


@dataclass(frozen=True)
class PipelineResult:
    verdict: Verdict
    detections: list[Detection]
    classification: Classification | None
    false_alarm: bool
    segmentation: Segmentation | None
    annotated: Image.Image
    timings: StageTimings


def _elapsed_ms(start: float) -> float:
    return round((time.perf_counter() - start) * 1000.0, 2)


def has_fire_evidence(detections: Sequence[Detection], classification: Classification) -> bool:
    return classification.label in FIRE_CLASSES or any(d.label == "fire" for d in detections)


def has_smoke_evidence(detections: Sequence[Detection], classification: Classification) -> bool:
    return classification.label in SMOKE_CLASSES or any(d.label == "smoke" for d in detections)


def decide_verdict(detections: Sequence[Detection], classification: Classification) -> Verdict:
    if classification.label == "neither":
        return "possible_false_alarm"
    fire = has_fire_evidence(detections, classification)
    smoke = has_smoke_evidence(detections, classification)
    if fire and smoke:
        return "fire_smoke"
    return "fire" if fire else "smoke"


class AnalysisPipeline:
    def __init__(self, detector: Detector, classifier: Classifier, segmenter: Segmenter) -> None:
        self.detector = detector
        self.classifier = classifier
        self.segmenter = segmenter

    def run(self, image: Image.Image, drone_height_m: float | None = None) -> PipelineResult:
        total_start = time.perf_counter()

        stage_start = time.perf_counter()
        detections = self.detector.predict(image)
        yolo_ms = _elapsed_ms(stage_start)

        if not detections:
            return PipelineResult(
                verdict="no_fire",
                detections=[],
                classification=None,
                false_alarm=False,
                segmentation=None,
                annotated=image.convert("RGB"),
                timings=StageTimings(yolo_ms=yolo_ms, cnn_ms=None, unet_ms=None, total_ms=_elapsed_ms(total_start)),
            )

        stage_start = time.perf_counter()
        classification = self.classifier.predict(image)
        cnn_ms = _elapsed_ms(stage_start)

        segmentation: Segmentation | None = None
        unet_ms: float | None = None
        if has_fire_evidence(detections, classification):
            stage_start = time.perf_counter()
            segmentation = self.segmenter.predict(image, drone_height_m)
            unet_ms = _elapsed_ms(stage_start)

        annotated = draw_detections(image, detections)
        return PipelineResult(
            verdict=decide_verdict(detections, classification),
            detections=detections,
            classification=classification,
            false_alarm=classification.label == "neither",
            segmentation=segmentation,
            annotated=annotated,
            timings=StageTimings(yolo_ms=yolo_ms, cnn_ms=cnn_ms, unet_ms=unet_ms, total_ms=_elapsed_ms(total_start)),
        )
