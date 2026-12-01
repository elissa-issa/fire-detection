from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app import strings
from app.models.types import BoxLabel, CnnLabel, ModelKind, Severity, Verdict


class AnalyzeParams(BaseModel):
    drone_height_m: float | None = Field(default=None, gt=0)


class MonitorFrameParams(AnalyzeParams):
    source: str = Field(default=strings.MONITOR_DEFAULT_SOURCE, min_length=1, max_length=64)


class BoxOut(BaseModel):
    x1: float
    y1: float
    x2: float
    y2: float
    label: BoxLabel
    confidence: float


class ClassificationOut(BaseModel):
    label: CnnLabel
    confidence: float
    probabilities: dict[CnnLabel, float]


class SegmentationOut(BaseModel):
    area_percent: float
    area_m2: float | None
    severity: Severity | None
    overlay_png_base64: str


class TimingsOut(BaseModel):
    yolo_ms: float
    cnn_ms: float | None
    unet_ms: float | None
    total_ms: float


class ModelStatusOut(BaseModel):
    yolo: ModelKind
    cnn: ModelKind
    unet: ModelKind


class AnalyzeResponse(BaseModel):
    verdict: Verdict
    message: str
    false_alarm: bool
    image_width: int
    image_height: int
    drone_height_m: float | None
    detections: list[BoxOut]
    classification: ClassificationOut | None
    segmentation: SegmentationOut | None
    annotated_image_png_base64: str
    timings_ms: TimingsOut
    models: ModelStatusOut


class MonitorEventOut(BaseModel):
    id: int
    source: str
    file_name: str
    received_at: datetime
    alert: bool
    analysis: AnalyzeResponse


class MonitorEventsResponse(BaseModel):
    last_id: int
    events: list[MonitorEventOut]


class HealthResponse(BaseModel):
    status: Literal["ok"]
    models: ModelStatusOut


class ErrorResponse(BaseModel):
    detail: str
