from fastapi.testclient import TestClient

from app import strings
from app.models.types import CNN_LABELS


def test_health_reports_model_status(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "models": {"yolo": "fake", "cnn": "fake", "unet": "fake"}}


def test_analyze_rejects_non_image_content_type(client: TestClient) -> None:
    response = client.post("/analyze", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert response.status_code == 415
    assert response.json()["detail"] == strings.ERROR_UNSUPPORTED_TYPE


def test_analyze_rejects_fake_image_bytes(client: TestClient) -> None:
    response = client.post("/analyze", files={"file": ("photo.png", b"not really a png", "image/png")})
    assert response.status_code == 415
    assert response.json()["detail"] == strings.ERROR_INVALID_IMAGE


def test_analyze_rejects_oversized_file(client: TestClient) -> None:
    response = client.post("/analyze", files={"file": ("big.png", b"0" * (2 * 1024 * 1024), "image/png")})
    assert response.status_code == 413


def test_analyze_rejects_non_positive_height(client: TestClient, sample_png_bytes: bytes) -> None:
    response = client.post(
        "/analyze",
        files={"file": ("photo.png", sample_png_bytes, "image/png")},
        data={"drone_height_m": "0"},
    )
    assert response.status_code == 422


def test_analyze_returns_full_response(client: TestClient, sample_png_bytes: bytes) -> None:
    response = client.post(
        "/analyze",
        files={"file": ("photo.png", sample_png_bytes, "image/png")},
        data={"drone_height_m": "40"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["verdict"] in {"no_fire", "smoke", "fire", "fire_smoke", "possible_false_alarm"}
    assert body["message"] == strings.VERDICT_MESSAGES[body["verdict"]]
    assert body["models"] == {"yolo": "fake", "cnn": "fake", "unet": "fake"}
    assert body["annotated_image_png_base64"]
    assert body["drone_height_m"] == 40.0
    if body["classification"] is not None:
        assert body["classification"]["label"] in CNN_LABELS
