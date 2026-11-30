import itertools
import threading
from collections import deque
from datetime import UTC, datetime

from app.models.types import Verdict
from app.schemas import AnalyzeResponse, MonitorEventOut, MonitorEventsResponse

ALERT_VERDICTS: frozenset[Verdict] = frozenset({"fire", "smoke", "fire_smoke"})


class MonitorLog:
    def __init__(self, capacity: int) -> None:
        self._events: deque[MonitorEventOut] = deque(maxlen=capacity)
        self._ids = itertools.count(1)
        self._last_id = 0
        self._lock = threading.Lock()

    def add(self, source: str, file_name: str, analysis: AnalyzeResponse) -> MonitorEventOut:
        with self._lock:
            self._last_id = next(self._ids)
            event = MonitorEventOut(
                id=self._last_id,
                source=source,
                file_name=file_name,
                received_at=datetime.now(UTC),
                alert=analysis.verdict in ALERT_VERDICTS,
                analysis=analysis,
            )
            self._events.append(event)
            return event

    def after(self, after_id: int) -> MonitorEventsResponse:
        with self._lock:
            return MonitorEventsResponse(
                last_id=self._last_id,
                events=[event for event in self._events if event.id > after_id],
            )
