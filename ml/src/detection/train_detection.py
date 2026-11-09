
from pathlib import Path
import torch
from ultralytics import YOLO


def train_detection():
    project_dir = Path(__file__).resolve().parent
    data_path = project_dir / "data.yaml"

    print("CUDA available:", torch.cuda.is_available())
    print("GPU:", torch.cuda.get_device_name(0))

    model = YOLO("yolov8n.pt")

    model.train(
        data=str(data_path),
        epochs=5,
        imgsz=640,
        batch=8,
        device=0,
        workers=0,
        project=str(project_dir / "training_results"),
        name="dfire_baseline",
        plots=True,
        seed=42
    )


if __name__ == "__main__":
    train_detection()
