import asyncio
import itertools
import logging
import threading
import time
from collections import deque
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import cv2
import numpy as np
import numpy.typing as npt
from PIL import Image
from pydantic import TypeAdapter

from app import strings
from app.config import Settings
from app.models.loader import ModelBundle
from app.models.types import BoxLabel, Detection, Verdict
from app.pipeline import AnalysisPipeline, PipelineResult
from app.schemas import (
    AlertOut,
    AlertsResponse,
    AlertStatus,
    CameraConfig,
    CameraDetailOut,
    CameraDetectionOut,
    CameraOut,
    CamerasResponse,
    CameraStatus,
    ModelStatusOut,
)

logger = logging.getLogger(__name__)

Frame = npt.NDArray[np.uint8]

SEVERITY: dict[CameraStatus, int] = {"safe": 0, "smoke": 1, "fire": 2}
VERDICT_STATUS: dict[Verdict, CameraStatus] = {
    "no_fire": "safe",
    "possible_false_alarm": "safe",
    "smoke": "smoke",
    "fire": "fire",
    "fire_smoke": "fire",
}
DEFAULT_FPS = 25.0
OFFLINE_AFTER_SECONDS = 5.0
RECONNECT_SECONDS = 5.0
IDLE_WAIT_SECONDS = 0.1
MJPEG_BOUNDARY = "frame"
MJPEG_MEDIA_TYPE = f"multipart/x-mixed-replace; boundary={MJPEG_BOUNDARY}"
BOX_COLORS: dict[BoxLabel, tuple[int, int, int]] = {"fire": (40, 40, 225), "smoke": (150, 150, 150)}
BOX_TEXT_COLORS: dict[BoxLabel, tuple[int, int, int]] = {"fire": (255, 255, 255), "smoke": (20, 20, 20)}
BOX_FONT = cv2.FONT_HERSHEY_SIMPLEX

CAMERA_LIST = TypeAdapter(list[CameraConfig])


def load_cameras(path: Path) -> list[CameraConfig]:
    if not path.is_file():
        logger.warning(strings.LOG_CAMERAS_MISSING, path)
        return []
    cameras = CAMERA_LIST.validate_json(path.read_bytes())
    seen: set[str] = set()
    for camera in cameras:
        if camera.id in seen:
            raise ValueError(strings.ERROR_DUPLICATE_CAMERA.format(camera_id=camera.id, path=path))
        seen.add(camera.id)
    return cameras


def is_stream_url(source: str) -> bool:
    return "://" in source


def resolve_source(source: str, videos_dir: Path) -> str:
    if is_stream_url(source):
        return source
    path = Path(source)
    return str(path if path.is_absolute() else videos_dir / path)


def stream_path(camera_id: str) -> str:
    return f"/monitor/cameras/{camera_id}/stream"


def to_rgb_image(frame: Frame) -> Image.Image:
    return Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))


def draw_stream_boxes(frame: Frame, detections: Sequence[Detection]) -> Frame:
    shown = frame.copy()
    height, width = shown.shape[:2]
    thickness = max(2, round(min(width, height) / 120))
    scale = max(0.45, min(width, height) / 600)
    for detection in detections:
        color = BOX_COLORS[detection.label]
        left, top = round(detection.x1), round(detection.y1)
        cv2.rectangle(shown, (left, top), (round(detection.x2), round(detection.y2)), color, thickness)
        text = strings.BOX_LABEL_TEMPLATE.format(label=detection.label, confidence=detection.confidence)
        (text_width, text_height), baseline = cv2.getTextSize(text, BOX_FONT, scale, 1)
        label_height = text_height + baseline + 4
        label_top = top - label_height if top >= label_height else top
        cv2.rectangle(shown, (left, label_top), (left + text_width + 6, label_top + label_height), color, -1)
        cv2.putText(
            shown,
            text,
            (left + 3, label_top + text_height + 2),
            BOX_FONT,
            scale,
            BOX_TEXT_COLORS[detection.label],
            1,
            cv2.LINE_AA,
        )
    return shown


class StatusTracker:
    def __init__(self, confirm_frames: int, cooldown_seconds: float) -> None:
        self.status: CameraStatus = "safe"
        self._confirm_frames = confirm_frames
        self._cooldown_seconds = cooldown_seconds
        self._recent: deque[CameraStatus] = deque(maxlen=confirm_frames)
        self._last_alert: tuple[float, AlertStatus] | None = None

    def observe(self, level: CameraStatus, now: float) -> AlertStatus | None:
        self._recent.append(level)
        target = self._target()
        if target is None or target == self.status:
            return None
        previous, self.status = self.status, target
        if target == "safe" or SEVERITY[target] <= SEVERITY[previous]:
            return None
        if self._last_alert is not None:
            alerted_at, alerted = self._last_alert
            if now - alerted_at < self._cooldown_seconds and SEVERITY[target] <= SEVERITY[alerted]:
                return None
        self._last_alert = (now, target)
        return target

    def _target(self) -> CameraStatus | None:
        if len(self._recent) < self._confirm_frames:
            return None
        if all(level == "safe" for level in self._recent):
            return "safe"
        if all(level != "safe" for level in self._recent):
            return min(self._recent, key=SEVERITY.__getitem__)
        return None


@dataclass(frozen=True)
class Observation:
    at: datetime
    verdict: Verdict
    status: CameraStatus
    confidence: float | None
    detections: tuple[Detection, ...]

    @classmethod
    def from_result(cls, result: PipelineResult) -> "Observation":
        status = VERDICT_STATUS[result.verdict]
        confidence: float | None = None
        if status != "safe":
            if result.classification is not None:
                confidence = result.classification.confidence
            elif result.detections:
                confidence = max(d.confidence for d in result.detections)
        return cls(
            at=datetime.now(UTC),
            verdict=result.verdict,
            status=status,
            confidence=confidence,
            detections=tuple(result.detections),
        )

    def to_out(self) -> CameraDetectionOut:
        return CameraDetectionOut(
            at=self.at,
            verdict=self.verdict,
            status=self.status,
            confidence=self.confidence,
            boxes=len(self.detections),
        )


class CameraFeed:
    def __init__(self, config: CameraConfig, source: str, max_width: int, jpeg_quality: int) -> None:
        self.config = config
        self.source = source
        self.fps = DEFAULT_FPS
        self._max_width = max_width
        self._jpeg_quality = jpeg_quality
        self._lock = threading.Lock()
        self._frame: Frame | None = None
        self._jpeg: bytes | None = None
        self._seq = 0
        self._frame_at: float | None = None
        self._detections: tuple[Detection, ...] = ()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def online(self) -> bool:
        with self._lock:
            frame_at = self._frame_at
        return frame_at is not None and time.monotonic() - frame_at < OFFLINE_AFTER_SECONDS

    def start(self) -> None:
        if not is_stream_url(self.source) and not Path(self.source).is_file():
            logger.warning(strings.LOG_CAMERA_SOURCE_MISSING, self.config.id, self.source)
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name=f"camera-{self.config.id}", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None

    def latest_frame(self) -> Frame | None:
        with self._lock:
            return None if self._frame is None else self._frame.copy()

    def latest_jpeg(self) -> tuple[int, bytes | None]:
        with self._lock:
            return self._seq, self._jpeg

    def set_detections(self, detections: Sequence[Detection]) -> None:
        with self._lock:
            self._detections = tuple(detections)

    def publish(self, frame: Frame) -> None:
        with self._lock:
            detections = self._detections
        shown = draw_stream_boxes(frame, detections) if detections else frame
        height, width = shown.shape[:2]
        if width > self._max_width:
            size = (self._max_width, max(1, round(height * self._max_width / width)))
            shown = cv2.resize(shown, size, interpolation=cv2.INTER_AREA)
        ok, encoded = cv2.imencode(".jpg", shown, [cv2.IMWRITE_JPEG_QUALITY, self._jpeg_quality])
        if not ok:
            return
        with self._lock:
            self._frame = frame
            self._jpeg = encoded.tobytes()
            self._seq += 1
            self._frame_at = time.monotonic()

    def _run(self) -> None:
        while not self._stop.is_set():
            capture = cv2.VideoCapture(self.source)
            if not capture.isOpened():
                capture.release()
                logger.warning(strings.LOG_CAMERA_UNAVAILABLE, self.config.id, RECONNECT_SECONDS)
                self._stop.wait(RECONNECT_SECONDS)
                continue
            fps = capture.get(cv2.CAP_PROP_FPS)
            self.fps = fps if 1.0 <= fps <= 120.0 else DEFAULT_FPS
            try:
                self._play(capture)
            finally:
                capture.release()

    def _play(self, capture: cv2.VideoCapture) -> None:
        looping = not is_stream_url(self.source)
        interval = 1.0 / self.fps
        next_at = time.monotonic()
        while not self._stop.is_set():
            ok, frame = capture.read()
            if not ok and looping:
                capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok, frame = capture.read()
            if not ok:
                return
            self.publish(frame)
            if not looping:
                continue
            next_at += interval
            delay = next_at - time.monotonic()
            if delay > 0:
                self._stop.wait(delay)
            elif delay < -1.0:
                next_at = time.monotonic()


async def mjpeg_stream(feed: CameraFeed) -> AsyncIterator[bytes]:
    seen = 0
    while True:
        seq, jpeg = feed.latest_jpeg()
        if jpeg is not None and seq != seen:
            seen = seq
            header = f"--{MJPEG_BOUNDARY}\r\nContent-Type: image/jpeg\r\nContent-Length: {len(jpeg)}\r\n\r\n"
            yield header.encode("ascii") + jpeg + b"\r\n"
        await asyncio.sleep(0.5 / feed.fps)


class MonitorService:
    def __init__(
        self,
        feeds: Sequence[CameraFeed],
        pipeline: AnalysisPipeline,
        models: ModelStatusOut,
        sample_seconds: float,
        confirm_frames: int,
        cooldown_seconds: float,
        capacity: int,
        recent_size: int,
    ) -> None:
        self._feeds = {feed.config.id: feed for feed in feeds}
        self._pipeline = pipeline
        self._models = models
        self._sample_seconds = sample_seconds
        self._capacity = capacity
        self._trackers = {camera_id: StatusTracker(confirm_frames, cooldown_seconds) for camera_id in self._feeds}
        self._recent: dict[str, deque[Observation]] = {
            camera_id: deque(maxlen=recent_size) for camera_id in self._feeds
        }
        self._next_due = dict.fromkeys(self._feeds, 0.0)
        self._alerts: dict[int, AlertOut] = {}
        self._ids = itertools.count(1)
        self._last_id = 0
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @classmethod
    def from_settings(cls, settings: Settings, bundle: ModelBundle) -> "MonitorService":
        feeds = [
            CameraFeed(
                camera,
                resolve_source(camera.source, settings.monitor_videos_dir),
                settings.monitor_stream_max_width,
                settings.monitor_stream_jpeg_quality,
            )
            for camera in load_cameras(settings.monitor_cameras_path)
        ]
        return cls(
            feeds,
            AnalysisPipeline(bundle.detector, bundle.classifier, bundle.segmenter),
            ModelStatusOut.model_validate(bundle.status()),
            settings.monitor_sample_seconds,
            settings.monitor_confirm_frames,
            settings.monitor_alert_cooldown_seconds,
            settings.monitor_capacity,
            settings.monitor_recent_detections,
        )

    def start(self) -> None:
        for feed in self._feeds.values():
            feed.start()
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="monitor-analysis", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=30)
            self._thread = None
        for feed in self._feeds.values():
            feed.stop()

    def feed(self, camera_id: str) -> CameraFeed | None:
        return self._feeds.get(camera_id)

    def analyze(self, camera_id: str) -> Observation | None:
        frame = self._feeds[camera_id].latest_frame()
        if frame is None:
            return None
        return self.record(camera_id, self._pipeline.run(to_rgb_image(frame)))

    def record(self, camera_id: str, result: PipelineResult) -> Observation:
        observation = Observation.from_result(result)
        feed = self._feeds[camera_id]
        feed.set_detections(observation.detections)
        with self._lock:
            self._recent[camera_id].append(observation)
            alert_status = self._trackers[camera_id].observe(observation.status, time.monotonic())
            if alert_status is not None:
                self._add_alert(feed.config, alert_status, observation)
        return observation

    def _add_alert(self, camera: CameraConfig, status: AlertStatus, observation: Observation) -> None:
        self._last_id = next(self._ids)
        self._alerts[self._last_id] = AlertOut(
            id=self._last_id,
            camera_id=camera.id,
            camera_name=camera.name,
            status=status,
            confidence=observation.confidence,
            created_at=observation.at,
            acknowledged=False,
        )
        while len(self._alerts) > self._capacity:
            del self._alerts[next(iter(self._alerts))]
        logger.info(strings.LOG_CAMERA_ALERT, self._last_id, status, camera.id)

    def _run(self) -> None:
        while not self._stop.is_set():
            now = time.monotonic()
            due = [
                camera_id
                for camera_id, feed in self._feeds.items()
                if self._next_due[camera_id] <= now and feed.online
            ]
            if not due:
                self._stop.wait(IDLE_WAIT_SECONDS)
                continue
            camera_id = min(due, key=self._next_due.__getitem__)
            self._next_due[camera_id] = now + self._sample_seconds
            try:
                self.analyze(camera_id)
            except Exception as error:
                logger.exception(strings.LOG_CAMERA_ANALYSIS_FAILED, camera_id, error)

    def _camera_fields(self, camera_id: str) -> dict[str, object]:
        feed = self._feeds[camera_id]
        recent = self._recent[camera_id]
        last = recent[-1] if recent else None
        return {
            "id": feed.config.id,
            "name": feed.config.name,
            "type": feed.config.type,
            "location": feed.config.location,
            "online": feed.online,
            "status": self._trackers[camera_id].status,
            "active_alert_id": max(
                (a.id for a in self._alerts.values() if a.camera_id == camera_id and not a.acknowledged),
                default=None,
            ),
            "last_detection": None if last is None else last.to_out(),
            "updated_at": None if last is None else last.at,
            "stream_url": stream_path(camera_id),
        }

    def cameras(self) -> CamerasResponse:
        with self._lock:
            cameras = [CameraOut.model_validate(self._camera_fields(camera_id)) for camera_id in self._feeds]
        return CamerasResponse(server_time=datetime.now(UTC), models=self._models, cameras=cameras)

    def camera(self, camera_id: str) -> CameraDetailOut | None:
        if camera_id not in self._feeds:
            return None
        with self._lock:
            fields = self._camera_fields(camera_id)
            fields["recent_detections"] = [o.to_out() for o in reversed(self._recent[camera_id])]
            return CameraDetailOut.model_validate(fields)

    def alerts_after(self, after_id: int) -> AlertsResponse:
        with self._lock:
            return AlertsResponse(
                last_id=self._last_id,
                unacknowledged=sum(1 for alert in self._alerts.values() if not alert.acknowledged),
                alerts=[alert for alert in self._alerts.values() if alert.id > after_id],
            )

    def acknowledge(self, alert_id: int) -> AlertOut | None:
        with self._lock:
            alert = self._alerts.get(alert_id)
            if alert is None:
                return None
            acknowledged = alert.model_copy(update={"acknowledged": True})
            self._alerts[alert_id] = acknowledged
            return acknowledged
