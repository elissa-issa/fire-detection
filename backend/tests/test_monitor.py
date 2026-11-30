from fastapi.testclient import TestClient

from app.monitor import ALERT_VERDICTS


def test_monitor_events_start_empty(client: TestClient) -> None:
    response = client.get("/monitor/events")
    assert response.status_code == 200
    assert response.json() == {"last_id": 0, "events": []}


def test_monitor_frame_is_analyzed_and_listed(client: TestClient, sample_png_bytes: bytes) -> None:
    posted = client.post(
        "/monitor/frames",
        files={"file": ("frame_001.png", sample_png_bytes, "image/png")},
        data={"source": "drone-2"},
    )
    assert posted.status_code == 200
    event = posted.json()
    assert event["id"] == 1
    assert event["source"] == "drone-2"
    assert event["file_name"] == "frame_001.png"
    assert event["alert"] == (event["analysis"]["verdict"] in ALERT_VERDICTS)

    listed = client.get("/monitor/events", params={"after_id": 0}).json()
    assert listed["last_id"] == 1
    assert [e["id"] for e in listed["events"]] == [1]
    assert client.get("/monitor/events", params={"after_id": 1}).json()["events"] == []


def test_monitor_frame_rejects_non_image(client: TestClient) -> None:
    response = client.post("/monitor/frames", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert response.status_code == 415
    assert client.get("/monitor/events").json()["events"] == []
