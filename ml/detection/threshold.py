import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from ultralytics import YOLO

from dfire import load_splits
from detection.train import pick_device

THRESHOLDS = [0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Image-level miss / false-alarm rates of the YOLO detector at several confidence thresholds"
    )
    p.add_argument("--data-root", type=Path, required=True)
    p.add_argument("--weights", type=Path, default=Path("runs/yolo/yolo26m_640/weights/best.pt"))
    p.add_argument("--split", choices=["val", "test"], default="val")
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--batch", type=int, default=16)
    p.add_argument("--device", default="auto")
    return p.parse_args()


def max_confidences(model: YOLO, paths: list[str], args: argparse.Namespace, device: str) -> np.ndarray:
    scores: list[float] = []
    for i in range(0, len(paths), args.batch):
        results = model.predict(
            source=paths[i:i + args.batch], imgsz=args.imgsz, conf=min(THRESHOLDS),
            device=device, verbose=False,
        )
        scores.extend(float(r.boxes.conf.max()) if len(r.boxes) else 0.0 for r in results)
        print(f"\r{min(i + args.batch, len(paths))}/{len(paths)} images", end="")
    print()
    return np.array(scores)


def sweep(scores: np.ndarray, labels: np.ndarray) -> pd.DataFrame:
    hazard = labels != "neither"
    rows: list[dict[str, float]] = []
    for t in THRESHOLDS:
        has_box = scores >= t
        row: dict[str, float] = {
            "conf": t,
            "missed_hazard_%": 100 * (hazard & ~has_box).sum() / hazard.sum(),
            "false_alarm_%": 100 * (~hazard & has_box).sum() / (~hazard).sum(),
            "image_acc_%": 100 * (has_box == hazard).mean(),
        }
        for label in ["smoke", "fire", "fire_smoke"]:
            mask = labels == label
            row[f"missed_{label}_%"] = 100 * (mask & ~has_box).sum() / mask.sum()
        rows.append(row)
    return pd.DataFrame(rows).round(2)


def main() -> None:
    args = parse_args()
    device = pick_device(args.device)
    splits = load_splits(args.data_root)
    df = splits.val if args.split == "val" else splits.test
    print(f"device: {device} | split: {args.split} | {len(df)} images")

    scores = max_confidences(YOLO(str(args.weights)), df["path"].tolist(), args, device)
    table = sweep(scores, df["label"].to_numpy())
    print(table.to_string(index=False))
    out = args.weights.parent.parent / f"threshold_sweep_{args.split}.csv"
    table.to_csv(out, index=False)
    print(f"saved {out}")


if __name__ == "__main__":
    main()
