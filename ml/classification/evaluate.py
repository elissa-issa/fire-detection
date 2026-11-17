import argparse
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)

from dfire import CLASSES, load_splits
from classification.data import eval_transform, make_loader
from classification.model import load_best, pick_device, predict_probs


@dataclass
class Candidate:
    run_dir: Path
    tta: bool
    val_acc: float
    val_f1: float
    val_fire_f1: float

    @property
    def name(self) -> str:
        return f"{self.run_dir.name}{' + TTA' if self.tta else ''}"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Compare trained classifiers on val (with/without TTA) and evaluate the winner on test"
    )
    p.add_argument("--data-root", type=Path, required=True)
    p.add_argument("--runs", type=Path, nargs="+", required=True)
    p.add_argument("--batch", type=int, default=32)
    p.add_argument("--workers", type=int, default=2)
    return p.parse_args()


def compare_on_val(args: argparse.Namespace, val_df: pd.DataFrame, device: torch.device) -> list[Candidate]:
    candidates: list[Candidate] = []
    for run_dir in args.runs:
        loaded = load_best(run_dir / "cnn_best.pth", device)
        loader = make_loader(val_df, eval_transform(loaded.img_size), False, args.batch, args.workers)
        for tta in (False, True):
            probs, y = predict_probs(loaded.model, loader, device, tta)
            pred = probs.argmax(1)
            c = Candidate(
                run_dir=run_dir,
                tta=tta,
                val_acc=float(accuracy_score(y, pred)),
                val_f1=float(f1_score(y, pred, average="macro")),
                val_fire_f1=float(f1_score(y, pred, average=None)[CLASSES.index("fire")]),
            )
            print(f"{c.name:20s} val acc {c.val_acc:.4f} | macro F1 {c.val_f1:.4f} | fire F1 {c.val_fire_f1:.3f}")
            candidates.append(c)
    return candidates


def hazard_summary(y_true: np.ndarray, y_pred: np.ndarray) -> str:
    neither = CLASSES.index("neither")
    fire_like = {CLASSES.index("fire"), CLASSES.index("fire_smoke")}
    hazard = y_true != neither
    missed = int((hazard & (y_pred == neither)).sum())
    false_alarms = int((~hazard & (y_pred != neither)).sum())
    fire_true = np.isin(y_true, list(fire_like))
    fire_hit = int((fire_true & np.isin(y_pred, list(fire_like))).sum())
    return (
        f"hazard images called 'neither': {missed}/{int(hazard.sum())} = {missed / hazard.sum():.1%}\n"
        f"'neither' images flagged as hazard: {false_alarms}/{int((~hazard).sum())} "
        f"= {false_alarms / (~hazard).sum():.1%}\n"
        f"fire present detected as fire/fire_smoke: {fire_hit}/{int(fire_true.sum())} "
        f"= {fire_hit / fire_true.sum():.1%}"
    )


def save_confusion(y_true: np.ndarray, y_pred: np.ndarray, path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    ConfusionMatrixDisplay(confusion_matrix(y_true, y_pred), display_labels=CLASSES).plot(
        ax=axes[0], cmap="Blues", colorbar=False,
    )
    axes[0].set_title("Test confusion matrix (counts)")
    ConfusionMatrixDisplay(confusion_matrix(y_true, y_pred, normalize="true"), display_labels=CLASSES).plot(
        ax=axes[1], cmap="Blues", colorbar=False, values_format=".2f",
    )
    axes[1].set_title("Normalized by true class")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def save_curves(run_dir: Path, path: Path) -> None:
    last = run_dir / "last.pth"
    if not last.exists():
        return
    h = pd.DataFrame(torch.load(last, map_location="cpu", weights_only=False)["history"])
    best_epoch = h.loc[h["val_f1"].idxmax(), "epoch"]
    fig, axes = plt.subplots(1, 3, figsize=(16, 4))
    axes[0].plot(h["epoch"], h["train_loss"], marker="o", label="train")
    axes[0].plot(h["epoch"], h["val_loss"], marker="o", label="val")
    axes[0].set_title("Loss")
    axes[1].plot(h["epoch"], h["train_acc"], marker="o", label="train")
    axes[1].plot(h["epoch"], h["val_acc"], marker="o", label="val")
    axes[1].set_title("Accuracy")
    axes[2].plot(h["epoch"], h["val_f1"], marker="o", label="val")
    axes[2].set_title("Val macro F1")
    for ax in axes:
        ax.axvline(best_epoch, color="gray", ls="--", label="best")
        ax.set_xlabel("epoch")
        ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main() -> None:
    args = parse_args()
    device = pick_device()
    print(f"device: {device}")
    splits = load_splits(args.data_root)
    print(splits.summary())

    candidates = compare_on_val(args, splits.val, device)
    winner = max(candidates, key=lambda c: c.val_f1)
    print(f"\nWINNER: {winner.name} (val macro F1 {winner.val_f1:.4f})\n")

    loaded = load_best(winner.run_dir / "cnn_best.pth", device)
    loader = make_loader(splits.test, eval_transform(loaded.img_size), False, args.batch, args.workers)
    probs, y_true = predict_probs(loaded.model, loader, device, winner.tta)
    y_pred = probs.argmax(1)

    val_table = "\n".join(
        f"{c.name:20s} val acc {c.val_acc:.4f} | macro F1 {c.val_f1:.4f} | fire F1 {c.val_fire_f1:.3f}"
        for c in candidates
    )
    report = (
        f"validation comparison\n{val_table}\n\n"
        f"winner: {winner.name}\n"
        f"test accuracy {accuracy_score(y_true, y_pred):.4f}\n\n"
        f"{classification_report(y_true, y_pred, target_names=CLASSES, digits=3)}\n"
        f"{hazard_summary(y_true, y_pred)}\n"
    )
    print(report)
    (winner.run_dir / "test_report.txt").write_text(report)
    save_confusion(y_true, y_pred, winner.run_dir / "confusion_matrix.png")
    save_curves(winner.run_dir, winner.run_dir / "training_curves.png")
    print(f"saved report and plots to {winner.run_dir}")


if __name__ == "__main__":
    main()
