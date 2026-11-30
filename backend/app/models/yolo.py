from pathlib import Path

from PIL import Image

from app import strings
from app.models.types import BoxLabel, Detection

YOLO_LABELS: dict[int, BoxLabel] = {0: "smoke", 1: "fire"}


class YoloDetector:
    is_fake: bool = False

    def __init__(self, weights_path: Path) -> None:
        from ultralytics import YOLO

        self.model = YOLO(str(weights_path))
        if self.model.task != "detect":
            raise ValueError(strings.YOLO_INCOMPATIBLE_TASK.format(path=weights_path, task=self.model.task))
        names = self.model.names
        if names != YOLO_LABELS:
            raise ValueError(strings.YOLO_INCOMPATIBLE_CLASSES.format(path=weights_path, names=names))

    def predict(self, image: Image.Image) -> list[Detection]:
        result = self.model.predict(image, imgsz=640, conf=0.15, verbose=False, save=False)[0]
        if result.boxes is None or len(result.boxes) == 0:
            return []

        boxes = result.boxes.cpu()
        return [
            Detection(x1=x1, y1=y1, x2=x2, y2=y2, label=YOLO_LABELS[int(class_id)], confidence=confidence)
            for (x1, y1, x2, y2), confidence, class_id in zip(
                boxes.xyxy.tolist(), boxes.conf.tolist(), boxes.cls.tolist(), strict=True
            )
        ]
