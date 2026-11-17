import math

from PIL import Image

from app.models.fakes import FakeClassifier, FakeDetector, FakeSegmenter
from app.models.types import CNN_LABELS
from app.utils.area import area_m2_from_percent, ground_footprint_m2


def test_fakes_are_deterministic(sample_image: Image.Image) -> None:
    assert FakeDetector().predict(sample_image) == FakeDetector().predict(sample_image)
    assert FakeClassifier().predict(sample_image) == FakeClassifier().predict(sample_image)
    first = FakeSegmenter(84.0, 62.0).predict(sample_image, 30.0)
    second = FakeSegmenter(84.0, 62.0).predict(sample_image, 30.0)
    assert (first.mask == second.mask).all()
    assert first.area_m2 == second.area_m2


def test_fake_outputs_are_plausible(sample_image: Image.Image) -> None:
    width, height = sample_image.size
    for detection in FakeDetector().predict(sample_image):
        assert 0 <= detection.x1 < detection.x2 <= width
        assert 0 <= detection.y1 < detection.y2 <= height
        assert 0 < detection.confidence < 1
    classification = FakeClassifier().predict(sample_image)
    assert classification.label in CNN_LABELS
    assert math.isclose(sum(classification.probabilities.values()), 1.0, abs_tol=1e-3)
    segmentation = FakeSegmenter(84.0, 62.0).predict(sample_image, None)
    assert segmentation.mask.shape == (height, width)
    assert segmentation.overlay.size == sample_image.size
    assert 0 < segmentation.area_percent < 100


def test_ground_footprint_matches_geometry() -> None:
    assert math.isclose(ground_footprint_m2(10.0, 90.0, 90.0), 400.0, rel_tol=1e-9)
    assert math.isclose(area_m2_from_percent(25.0, 10.0, 90.0, 90.0) or 0.0, 100.0, rel_tol=1e-9)
    assert area_m2_from_percent(25.0, None, 90.0, 90.0) is None
