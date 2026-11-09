
from pathlib import Path
import torch
from ultralytics import YOLO


def train_detection():
    project_dir = Path(__file__).resolve().parent

    data_path = project_dir / "data.yaml"

    previous_weights = (
        project_dir
        / "training_results"
        / "dfire_baseline"
        / "weights"
        / "best.pt"
    )

    if not previous_weights.exists():
        raise FileNotFoundError(
            f"Previous model not found: {previous_weights}"
        )

    print("CUDA available:", torch.cuda.is_available())
    print("GPU:", torch.cuda.get_device_name(0))

    model = YOLO(str(previous_weights))

    model.train(
        data=str(data_path),
        epochs=25,
        imgsz=640,
        batch=8,
        device=0,
        workers=0,
        project=str(project_dir / "training_results"),
        name="dfire_30_epochs",
        plots=True,
        seed=42,
        patience=10
    )


if __name__ == "__main__":
    train_detection()
