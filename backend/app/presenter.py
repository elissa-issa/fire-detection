from PIL import Image

from app import strings
from app.models.loader import ModelBundle
from app.pipeline import PipelineResult
from app.schemas import (
    AnalyzeResponse,
    BoxOut,
    ClassificationOut,
    ModelStatusOut,
    SegmentationOut,
    TimingsOut,
)
from app.utils.image_io import encode_png_base64


def model_status(bundle: ModelBundle) -> ModelStatusOut:
    return ModelStatusOut.model_validate(bundle.status())


def build_analyze_response(
    result: PipelineResult,
    image: Image.Image,
    drone_height_m: float | None,
    bundle: ModelBundle,
) -> AnalyzeResponse:
    classification = result.classification
    segmentation = result.segmentation
    return AnalyzeResponse(
        verdict=result.verdict,
        message=strings.VERDICT_MESSAGES[result.verdict],
        false_alarm=result.false_alarm,
        image_width=image.width,
        image_height=image.height,
        drone_height_m=drone_height_m,
        detections=[
            BoxOut(x1=d.x1, y1=d.y1, x2=d.x2, y2=d.y2, label=d.label, confidence=d.confidence)
            for d in result.detections
        ],
        classification=None
        if classification is None
        else ClassificationOut(
            label=classification.label,
            confidence=classification.confidence,
            probabilities=classification.probabilities,
        ),
        segmentation=None
        if segmentation is None
        else SegmentationOut(
            area_percent=segmentation.area_percent,
            area_m2=segmentation.area_m2,
            severity=segmentation.severity,
            overlay_png_base64=encode_png_base64(segmentation.overlay),
        ),
        annotated_image_png_base64=encode_png_base64(result.annotated),
        timings_ms=TimingsOut(
            yolo_ms=result.timings.yolo_ms,
            cnn_ms=result.timings.cnn_ms,
            unet_ms=result.timings.unet_ms,
            total_ms=result.timings.total_ms,
        ),
        models=model_status(bundle),
    )
