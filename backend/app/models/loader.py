import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from app import strings
from app.config import Settings
from app.models.fakes import FakeClassifier, FakeDetector, FakeSegmenter
from app.models.protocols import Classifier, Detector, Segmenter
from app.models.types import ModelKind
from app.models.unet import UNetSegmenter
from app.models.yolo import YoloDetector

logger = logging.getLogger(__name__)

ModelT = TypeVar("ModelT", Detector, Classifier, Segmenter)


@dataclass(frozen=True)
class ModelBundle:
    detector: Detector
    classifier: Classifier
    segmenter: Segmenter

    def status(self) -> dict[str, ModelKind]:
        return {
            "yolo": "fake" if self.detector.is_fake else "real",
            "cnn": "fake" if self.classifier.is_fake else "real",
            "unet": "fake" if self.segmenter.is_fake else "real",
        }


def _load_or_fake(
    name: str,
    use_fake: bool,
    weights_path: Path,
    build_real: Callable[[], ModelT],
    build_fake: Callable[[], ModelT],
) -> ModelT:
    if use_fake:
        model = build_fake()
    elif not weights_path.is_file():
        logger.warning(strings.LOG_WEIGHTS_MISSING, name, weights_path)
        model = build_fake()
    else:
        try:
            model = build_real()
        except Exception as error:
            logger.warning(strings.LOG_LOAD_FAILED, name, error)
            model = build_fake()
    logger.info(strings.LOG_MODEL_LOADED, name, "fake" if model.is_fake else "real")
    return model


def _build_cnn(settings: Settings) -> Classifier:
    from app.models.cnn import CnnClassifier

    return CnnClassifier(settings.cnn_weights_path, tta=settings.cnn_tta)


def load_models(settings: Settings) -> ModelBundle:
    hfov, vfov = settings.camera_hfov_deg, settings.camera_vfov_deg
    detector: Detector = _load_or_fake(
        "YOLO",
        settings.use_fake_yolo,
        settings.yolo_weights_path,
        lambda: YoloDetector(settings.yolo_weights_path),
        FakeDetector,
    )
    classifier: Classifier = _load_or_fake(
        "CNN",
        settings.use_fake_cnn,
        settings.cnn_weights_path,
        lambda: _build_cnn(settings),
        FakeClassifier,
    )
    calibrated_fov = {"camera_hfov_deg", "camera_vfov_deg"} <= settings.model_fields_set
    segmenter: Segmenter = _load_or_fake(
        "U-Net",
        settings.use_fake_unet,
        settings.unet_weights_path,
        lambda: UNetSegmenter(
            settings.unet_weights_path,
            hfov if calibrated_fov else None,
            vfov if calibrated_fov else None,
        ),
        lambda: FakeSegmenter(hfov, vfov),
    )
    return ModelBundle(detector=detector, classifier=classifier, segmenter=segmenter)
