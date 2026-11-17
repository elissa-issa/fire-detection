from PIL import Image

from app.models.fakes import FakeClassifier, FakeDetector, FakeSegmenter
from app.models.types import BoxLabel, CnnLabel, Detection
from app.pipeline import AnalysisPipeline


def box(label: BoxLabel) -> Detection:
    return Detection(x1=10.0, y1=10.0, x2=60.0, y2=50.0, label=label, confidence=0.8)


def make_pipeline(detections: list[Detection], cnn_label: CnnLabel) -> AnalysisPipeline:
    return AnalysisPipeline(
        detector=FakeDetector(detections),
        classifier=FakeClassifier(label=cnn_label),
        segmenter=FakeSegmenter(hfov_deg=84.0, vfov_deg=62.0),
    )


def test_stops_after_yolo_when_no_boxes(sample_image: Image.Image) -> None:
    result = make_pipeline([], "fire").run(sample_image, drone_height_m=50.0)
    assert result.verdict == "no_fire"
    assert result.classification is None
    assert result.segmentation is None
    assert result.timings.cnn_ms is None
    assert result.timings.unet_ms is None


def test_false_alarm_when_cnn_says_neither(sample_image: Image.Image) -> None:
    result = make_pipeline([box("smoke")], "neither").run(sample_image)
    assert result.false_alarm is True
    assert result.verdict == "possible_false_alarm"
    assert result.segmentation is None


def test_false_alarm_with_fire_box_still_segments(sample_image: Image.Image) -> None:
    result = make_pipeline([box("fire")], "neither").run(sample_image)
    assert result.false_alarm is True
    assert result.segmentation is not None


def test_unet_skipped_for_smoke_only(sample_image: Image.Image) -> None:
    result = make_pipeline([box("smoke")], "smoke").run(sample_image, drone_height_m=50.0)
    assert result.verdict == "smoke"
    assert result.false_alarm is False
    assert result.segmentation is None
    assert result.timings.unet_ms is None


def test_unet_runs_when_yolo_finds_fire_box(sample_image: Image.Image) -> None:
    result = make_pipeline([box("fire"), box("smoke")], "smoke").run(sample_image)
    assert result.verdict == "fire_smoke"
    assert result.segmentation is not None


def test_area_m2_null_without_height(sample_image: Image.Image) -> None:
    result = make_pipeline([box("fire")], "fire").run(sample_image)
    assert result.segmentation is not None
    assert result.segmentation.area_percent > 0
    assert result.segmentation.area_m2 is None


def test_area_m2_positive_with_height(sample_image: Image.Image) -> None:
    result = make_pipeline([box("fire")], "fire_smoke").run(sample_image, drone_height_m=80.0)
    assert result.verdict == "fire_smoke"
    assert result.segmentation is not None
    assert result.segmentation.area_m2 is not None
    assert result.segmentation.area_m2 > 0


def test_annotated_image_matches_input_size(sample_image: Image.Image) -> None:
    result = make_pipeline([box("fire")], "fire").run(sample_image)
    assert result.annotated.size == sample_image.size
