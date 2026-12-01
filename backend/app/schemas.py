from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app import strings
from app.models.types import BoxLabel, CnnLabel, ModelKind, Severity, Verdict

CameraType = Literal["cctv", "drone"]
CameraStatus = Literal["safe", "smoke", "fire"]
AlertStatus = Literal["smoke", "fire"]


class AnalyzeParams(BaseModel):
    drone_height_m: float | None = Field(default=None, gt=0)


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


class CameraConfig(BaseModel):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,32}$")
    name: str = Field(min_length=1, max_length=64)
    type: CameraType
    source: str = Field(min_length=1)
    location: str | None = Field(default=None, max_length=64)


class CameraDetectionOut(BaseModel):
    at: datetime
    verdict: Verdict
    status: CameraStatus
    confidence: float | None
    boxes: int


class CameraOut(BaseModel):
    id: str
    name: str
    type: CameraType
    location: str | None
    online: bool
    status: CameraStatus
    active_alert_id: int | None
    last_detection: CameraDetectionOut | None
    updated_at: datetime | None
    stream_url: str


class CameraDetailOut(CameraOut):
    recent_detections: list[CameraDetectionOut]


class CamerasResponse(BaseModel):
    server_time: datetime
    models: ModelStatusOut
    cameras: list[CameraOut]


class AlertOut(BaseModel):
    id: int
    camera_id: str
    camera_name: str
    status: AlertStatus
    confidence: float | None
    created_at: datetime
    acknowledged: bool


class AlertsResponse(BaseModel):
    last_id: int
    unacknowledged: int
    alerts: list[AlertOut]


class HealthResponse(BaseModel):
    status: Literal["ok"]
    models: ModelStatusOut


class ErrorResponse(BaseModel):
    detail: str
