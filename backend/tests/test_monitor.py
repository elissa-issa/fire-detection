import asyncio
import time
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import strings
from app.config import Settings
from app.models.loader import ModelBundle
from app.models.fakes import FakeClassifier, FakeDetector, FakeSegmenter
from app.models.types import CnnLabel, Detection
from app.monitor import (
    BOX_COLORS,
    MJPEG_BOUNDARY,
    CameraFeed,
    MonitorService,
    StatusTracker,
    draw_stream_boxes,
    load_cameras,
    mjpeg_stream,
    resolve_source,
)
from app.schemas import AlertStatus, CameraConfig, CameraStatus

FIRE_BOX = Detection(x1=4, y1=4, x2=30, y2=30, label="fire", confidence=0.91)
SMOKE_BOX = Detection(x1=4, y1=4, x2=30, y2=30, label="smoke", confidence=0.8)
BLACK_FRAME = np.zeros((48, 64, 3), dtype=np.uint8)
CLIP_CONFIG = CameraConfig(id="CAM-09", name="Clip", type="cctv", source="clip.avi")


def make_bundle(detections: list[Detection], label: CnnLabel = "fire") -> ModelBundle:
    return ModelBundle(FakeDetector(detections), FakeClassifier(label, 0.88), FakeSegmenter(84.0, 62.0))


def make_service(settings: Settings, bundle: ModelBundle) -> MonitorService:
    service = MonitorService.from_settings(settings, bundle)
    for camera_id in ("CAM-01", "UAV-01"):
        feed = service.feed(camera_id)
        assert feed is not None
        feed.publish(BLACK_FRAME)
    return service


def observe_all(tracker: StatusTracker, levels: list[CameraStatus], start: float = 0) -> list[AlertStatus | None]:
    return [tracker.observe(level, start + offset) for offset, level in enumerate(levels)]


def test_tracker_needs_consecutive_positive_frames() -> None:
    tracker = StatusTracker(confirm_frames=2, cooldown_seconds=60)
    assert observe_all(tracker, ["fire", "safe", "fire"]) == [None, None, None]
    assert tracker.status == "safe"
    assert observe_all(tracker, ["fire", "fire"], start=3) == ["fire", None]
    assert tracker.status == "fire"


def test_tracker_returns_to_safe_after_consecutive_negative_frames() -> None:
    tracker = StatusTracker(confirm_frames=2, cooldown_seconds=60)
    observe_all(tracker, ["smoke", "smoke", "safe"])
    assert tracker.status == "smoke"
    assert tracker.observe("safe", 3) is None
    assert tracker.status == "safe"


def test_tracker_cooldown_blocks_repeated_alerts_but_not_escalation() -> None:
    tracker = StatusTracker(confirm_frames=2, cooldown_seconds=60)
    assert observe_all(tracker, ["smoke", "smoke", "safe", "safe", "smoke", "smoke"]) == [
        None, "smoke", None, None, None, None,
    ]
    assert observe_all(tracker, ["fire", "fire", "smoke", "smoke", "fire", "fire"], start=6) == [
        None, "fire", None, None, None, None,
    ]
    assert observe_all(tracker, ["safe", "safe", "fire", "fire"], start=100) == [None, None, None, "fire"]


def test_tracker_mixed_positive_frames_confirm_smoke() -> None:
    tracker = StatusTracker(confirm_frames=2, cooldown_seconds=60)
    assert observe_all(tracker, ["fire", "smoke"]) == [None, "smoke"]


def test_load_cameras_rejects_duplicate_ids(tmp_path: Path) -> None:
    path = tmp_path / "cameras.json"
    camera = '{"id": "CAM-01", "name": "A", "type": "cctv", "source": "a.mp4"}'
    path.write_text(f"[{camera}, {camera}]", encoding="utf-8")
    with pytest.raises(ValueError, match="CAM-01"):
        load_cameras(path)


def test_load_cameras_without_file_returns_no_cameras(tmp_path: Path) -> None:
    assert load_cameras(tmp_path / "missing.json") == []


def test_resolve_source_keeps_urls_and_joins_files(tmp_path: Path) -> None:
    assert resolve_source("rtsp://10.0.0.5/live", tmp_path) == "rtsp://10.0.0.5/live"
    assert resolve_source("fire.mp4", tmp_path) == str(tmp_path / "fire.mp4")


def test_fire_camera_alerts_once_and_can_be_acknowledged(fake_settings: Settings) -> None:
    service = make_service(fake_settings, make_bundle([FIRE_BOX]))
    for _ in range(5):
        service.analyze("CAM-01")
    page = service.alerts_after(0)
    assert page.last_id == 1
    assert page.unacknowledged == 1
    [alert] = page.alerts
    assert (alert.camera_id, alert.camera_name, alert.status, alert.confidence) == (
        "CAM-01",
        "Forest Camera 1",
        "fire",
        0.88,
    )
    camera = service.camera("CAM-01")
    assert camera is not None
    assert camera.status == "fire"
    assert camera.active_alert_id == 1
    assert camera.last_detection is not None
    assert camera.last_detection.verdict == "fire"
    assert camera.last_detection.boxes == 1
    assert len(camera.recent_detections) == 5

    acknowledged = service.acknowledge(1)
    assert acknowledged is not None and acknowledged.acknowledged
    assert service.alerts_after(0).unacknowledged == 0
    assert service.alerts_after(1).alerts == []
    assert service.acknowledge(99) is None
    after_ack = service.camera("CAM-01")
    assert after_ack is not None and after_ack.active_alert_id is None


def test_negative_camera_stays_safe(fake_settings: Settings) -> None:
    service = make_service(fake_settings, make_bundle([]))
    for _ in range(5):
        service.analyze("UAV-01")
    assert service.alerts_after(0).alerts == []
    camera = service.camera("UAV-01")
    assert camera is not None
    assert camera.status == "safe"
    assert camera.last_detection is not None
    assert camera.last_detection.confidence is None


def test_false_alarm_verdict_counts_as_safe(fake_settings: Settings) -> None:
    service = make_service(fake_settings, make_bundle([SMOKE_BOX], label="neither"))
    for _ in range(3):
        observation = service.analyze("CAM-01")
        assert observation is not None and observation.verdict == "possible_false_alarm"
    assert service.alerts_after(0).alerts == []


def test_camera_feed_plays_video_file(sample_clip: Path) -> None:
    feed = CameraFeed(CLIP_CONFIG, str(sample_clip), max_width=640, jpeg_quality=75)
    feed.start()
    try:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and feed.latest_jpeg()[0] < 10:
            time.sleep(0.05)
        seq, jpeg = feed.latest_jpeg()
        assert seq >= 10
        assert jpeg is not None and jpeg.startswith(b"\xff\xd8")
        assert feed.online
        assert feed.fps == pytest.approx(10.0)
    finally:
        feed.stop()


def test_camera_feed_draws_boxes_and_limits_width() -> None:
    feed = CameraFeed(CLIP_CONFIG, "clip.avi", max_width=32, jpeg_quality=90)
    feed.publish(BLACK_FRAME)
    _, plain = feed.latest_jpeg()
    feed.set_detections([FIRE_BOX])
    feed.publish(BLACK_FRAME)
    _, boxed = feed.latest_jpeg()
    assert plain is not None and boxed is not None
    assert boxed != plain
    decoded = cv2.imdecode(np.frombuffer(boxed, np.uint8), cv2.IMREAD_COLOR)
    assert decoded.shape[1] == 32


def test_mjpeg_stream_yields_jpeg_parts() -> None:
    feed = CameraFeed(CLIP_CONFIG, "clip.avi", max_width=640, jpeg_quality=75)
    feed.publish(BLACK_FRAME)

    async def first_part() -> bytes:
        stream = mjpeg_stream(feed)
        part = await anext(stream)
        await stream.aclose()
        return part

    part = asyncio.run(first_part())
    header, _, body = part.partition(b"\r\n\r\n")
    assert header.startswith(f"--{MJPEG_BOUNDARY}".encode())
    assert b"Content-Type: image/jpeg" in header
    assert body.startswith(b"\xff\xd8")
    assert body.endswith(b"\r\n")


def test_cameras_endpoint_lists_configured_cameras(client: TestClient) -> None:
    response = client.get("/monitor/cameras")
    assert response.status_code == 200
    body = response.json()
    assert "server_time" in body
    assert body["models"] == {"yolo": "fake", "cnn": "fake", "unet": "fake"}
    assert [c["id"] for c in body["cameras"]] == ["CAM-01", "UAV-01"]
    assert body["cameras"][1] == {
        "id": "UAV-01",
        "name": "Drone 1",
        "type": "drone",
        "location": "Ridge",
        "online": False,
        "status": "safe",
        "active_alert_id": None,
        "last_detection": None,
        "updated_at": None,
        "stream_url": "/monitor/cameras/UAV-01/stream",
    }


def test_camera_detail_and_alert_endpoints(client: TestClient) -> None:
    service: MonitorService = client.app.state.monitor
    feed = service.feed("CAM-01")
    assert feed is not None
    feed.publish(BLACK_FRAME)
    service.analyze("CAM-01")

    detail = client.get("/monitor/cameras/CAM-01")
    assert detail.status_code == 200
    assert len(detail.json()["recent_detections"]) == 1
    assert detail.json()["online"] is True

    alerts = client.get("/monitor/alerts", params={"after_id": 0})
    assert alerts.status_code == 200
    assert set(alerts.json()) == {"last_id", "unacknowledged", "alerts"}


def test_unknown_camera_and_alert_return_404(client: TestClient) -> None:
    for path in ("/monitor/cameras/NOPE", "/monitor/cameras/NOPE/stream"):
        response = client.get(path)
        assert response.status_code == 404
        assert response.json()["detail"] == strings.ERROR_CAMERA_NOT_FOUND.format(camera_id="NOPE")
    response = client.post("/monitor/alerts/7/ack")
    assert response.status_code == 404
    assert response.json()["detail"] == strings.ERROR_ALERT_NOT_FOUND.format(alert_id=7)


def test_old_image_monitor_endpoints_are_gone(client: TestClient, sample_png_bytes: bytes) -> None:
    assert client.get("/monitor/events").status_code == 404
    posted = client.post("/monitor/frames", files={"file": ("f.png", sample_png_bytes, "image/png")})
    assert posted.status_code in (404, 405)


def test_stream_boxes_use_red_for_fire_and_grey_for_smoke() -> None:
    frame = np.zeros((200, 300, 3), dtype=np.uint8)
    fire = Detection(x1=20, y1=60, x2=120, y2=160, label="fire", confidence=0.9)
    smoke = Detection(x1=150, y1=60, x2=280, y2=160, label="smoke", confidence=0.6)
    shown = draw_stream_boxes(frame, [fire, smoke])
    assert tuple(shown[110, 20]) == BOX_COLORS["fire"]
    assert tuple(shown[110, 150]) == BOX_COLORS["smoke"]
    assert BOX_COLORS["fire"][2] > BOX_COLORS["fire"][0]
    assert frame.sum() == 0
