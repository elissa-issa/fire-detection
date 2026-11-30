import argparse
from pathlib import Path

import pandas as pd
import torch
from ultralytics import YOLO

from dfire import Splits, load_splits


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Train a YOLO fire/smoke detector on D-Fire")
    p.add_argument("--data-root", type=Path, required=True)
    p.add_argument("--out", type=Path, default=Path("runs/yolo"))
    p.add_argument("--model", default="yolo26m.pt")
    p.add_argument("--name", default="yolo26m_640")
    p.add_argument("--epochs", type=int, default=50)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--fraction", type=float, default=1.0)
    p.add_argument("--device", default="auto")
    p.add_argument("--conf", type=float, default=0.15)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--eval-only", action="store_true")
    return p.parse_args()


def pick_device(choice: str) -> str:
    if choice != "auto":
        return choice
    if torch.cuda.is_available():
        return "0"
    if hasattr(torch, "xpu") and torch.xpu.is_available():
        return "xpu:0"
    return "cpu"


def write_dataset_yaml(splits: Splits, out: Path) -> Path:
    lists = out.resolve() / "lists"
    lists.mkdir(parents=True, exist_ok=True)
    for name, df in [("train", splits.train), ("val", splits.val), ("test", splits.test)]:
        (lists / f"{name}.txt").write_text("\n".join(df["path"]))
    data_yaml = lists / "data.yaml"
    data_yaml.write_text(
        f"train: {(lists / 'train.txt').as_posix()}\n"
        f"val: {(lists / 'val.txt').as_posix()}\n"
        f"test: {(lists / 'test.txt').as_posix()}\n"
        "names:\n  0: smoke\n  1: fire\n"
    )
    return data_yaml


def train(args: argparse.Namespace, data_yaml: Path, device: str) -> None:
    if args.resume:
        YOLO(str(args.out.resolve() / args.name / "weights" / "last.pt")).train(resume=True)
        return
    YOLO(args.model).train(
        data=str(data_yaml),
        imgsz=args.imgsz,
        epochs=args.epochs,
        batch=args.batch,
        workers=args.workers,
        fraction=args.fraction,
        device=device,
        project=str(args.out.resolve()),
        name=args.name,
        exist_ok=True,
        patience=15,
        seed=42,
        plots=True,
    )


def image_level_check(model: YOLO, test_df: pd.DataFrame, args: argparse.Namespace, device: str) -> list[str]:
    paths = test_df["path"].tolist()
    has_box: list[bool] = []
    for i in range(0, len(paths), args.batch):
        for r in model.predict(
            source=paths[i:i + args.batch], imgsz=args.imgsz, conf=args.conf,
            device=device, verbose=False,
        ):
            has_box.append(len(r.boxes) > 0)
    df = test_df.assign(has_box=has_box)
    hazard = df["label"] != "neither"
    missed = int((hazard & ~df["has_box"]).sum())
    false_alarms = int((~hazard & df["has_box"]).sum())
    lines = [
        f"image-level check at conf {args.conf}",
        f"  fire/smoke images with NO box (pipeline says 'No Fire'): "
        f"{missed}/{int(hazard.sum())} = {missed / hazard.sum():.1%}",
        f"  'neither' images WITH a box (passed on to the CNN): "
        f"{false_alarms}/{int((~hazard).sum())} = {false_alarms / (~hazard).sum():.1%}",
    ]
    for label in ["smoke", "fire", "fire_smoke"]:
        sub = df[df["label"] == label]
        miss = int((~sub["has_box"]).sum())
        lines.append(f"  missed {label:10s} {miss}/{len(sub)} = {miss / len(sub):.1%}")
    return lines


def evaluate(args: argparse.Namespace, data_yaml: Path, test_df: pd.DataFrame, device: str) -> None:
    run_dir = args.out.resolve() / args.name
    model = YOLO(str(run_dir / "weights" / "best.pt"))
    metrics = model.val(
        data=str(data_yaml), split="test", imgsz=args.imgsz, batch=args.batch, device=device,
        project=str(args.out.resolve()), name=f"{args.name}_test", exist_ok=True,
    )
    lines = [f"test mAP50 {metrics.box.map50:.4f} | mAP50-95 {metrics.box.map:.4f}"]
    for i, c in enumerate(metrics.box.ap_class_index):
        lines.append(
            f"  {model.names[int(c)]:6s} P {metrics.box.p[i]:.3f} "
            f"R {metrics.box.r[i]:.3f} mAP50 {metrics.box.ap50[i]:.3f}"
        )
    lines.append("")
    lines.extend(image_level_check(model, test_df, args, device))
    report = "\n".join(lines)
    print(report)
    (run_dir / "test_report.txt").write_text(report)


def main() -> None:
    args = parse_args()
    device = pick_device(args.device)
    print(f"device: {device}")
    splits = load_splits(args.data_root)
    print(splits.summary())
    data_yaml = write_dataset_yaml(splits, args.out)
    if not args.eval_only:
        train(args, data_yaml, device)
    evaluate(args, data_yaml, splits.test, device)


if __name__ == "__main__":
    main()
