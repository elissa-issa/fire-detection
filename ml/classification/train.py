import argparse
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd
import torch
from sklearn.metrics import f1_score
from torch import nn
from torch.utils.data import DataLoader

from dfire import CLASSES, load_splits
from classification.data import eval_transform, make_loader, train_transform
from classification.model import build_model, pick_device, save_best, use_amp


@dataclass
class EpochStats:
    epoch: int
    train_loss: float
    train_acc: float
    val_loss: float
    val_acc: float
    val_f1: float


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Train the EfficientNet fire/smoke classifier on D-Fire")
    p.add_argument("--data-root", type=Path, required=True)
    p.add_argument("--out", type=Path, default=Path("runs/cnn_320"))
    p.add_argument("--img-size", type=int, default=320)
    p.add_argument("--batch", type=int, default=32)
    p.add_argument("--epochs", type=int, default=20)
    p.add_argument("--lr", type=float, default=3e-4)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--fresh", action="store_true")
    p.add_argument("--no-pretrained", action="store_true")
    return p.parse_args()


def class_weights(labels: pd.Series, device: torch.device) -> torch.Tensor:
    counts = labels.value_counts().reindex(range(len(CLASSES)), fill_value=1).values
    return torch.tensor(len(labels) / (len(CLASSES) * counts), dtype=torch.float32, device=device)


def run_epoch(
    model: nn.Module,
    loader: DataLoader[tuple[torch.Tensor, int]],
    criterion: nn.Module,
    device: torch.device,
    optimizer: torch.optim.Optimizer | None = None,
    scheduler: torch.optim.lr_scheduler.LRScheduler | None = None,
    scaler: torch.amp.GradScaler | None = None,
) -> tuple[float, float, float]:
    training = optimizer is not None
    model.train(training)
    total = 0.0
    preds: list[torch.Tensor] = []
    labels: list[torch.Tensor] = []
    with torch.set_grad_enabled(training):
        for x, y in loader:
            x = x.to(device, non_blocking=True)
            y = y.to(device, non_blocking=True)
            with torch.autocast(device.type, dtype=torch.float16, enabled=use_amp(device)):
                out = model(x)
                loss = criterion(out, y)
            if optimizer is not None and scheduler is not None and scaler is not None:
                optimizer.zero_grad(set_to_none=True)
                scaler.scale(loss).backward()
                scaler.step(optimizer)
                scaler.update()
                scheduler.step()
            total += loss.item() * x.size(0)
            preds.append(out.argmax(1).cpu())
            labels.append(y.cpu())
    p = torch.cat(preds).numpy()
    t = torch.cat(labels).numpy()
    return total / len(t), float((p == t).mean()), float(f1_score(t, p, average="macro"))


def main() -> None:
    args = parse_args()
    device = pick_device()
    print(f"device: {device}")

    splits = load_splits(args.data_root)
    print(splits.summary())

    train_dl = make_loader(splits.train, train_transform(args.img_size), True, args.batch, args.workers)
    val_dl = make_loader(splits.val, eval_transform(args.img_size), False, args.batch, args.workers)

    model = build_model(len(CLASSES), pretrained=not args.no_pretrained).to(device)
    criterion = nn.CrossEntropyLoss(weight=class_weights(splits.train["y"], device), label_smoothing=0.1)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.OneCycleLR(
        optimizer, max_lr=args.lr, epochs=args.epochs,
        steps_per_epoch=len(train_dl), pct_start=0.1,
    )
    scaler = torch.amp.GradScaler(device.type, enabled=use_amp(device))

    args.out.mkdir(parents=True, exist_ok=True)
    last_path = args.out / "last.pth"
    best_path = args.out / "cnn_best.pth"
    if args.fresh:
        last_path.unlink(missing_ok=True)
        best_path.unlink(missing_ok=True)

    start, best_f1 = 0, 0.0
    history: list[dict[str, float]] = []
    if last_path.exists():
        ck = torch.load(last_path, map_location=device, weights_only=False)
        saved_epochs = ck.get("epochs", args.epochs)
        if saved_epochs != args.epochs:
            raise SystemExit(
                f"{last_path} was trained with --epochs {saved_epochs}. "
                f"Resume with --epochs {saved_epochs}, or start over with --fresh."
            )
        model.load_state_dict(ck["model"])
        optimizer.load_state_dict(ck["opt"])
        scheduler.load_state_dict(ck["sched"])
        scaler.load_state_dict(ck["scaler"])
        start, best_f1, history = ck["epoch"] + 1, ck["best_f1"], ck["history"]
        print(f"resumed from epoch {start}, best val F1 so far {best_f1:.3f}")

    for epoch in range(start, args.epochs):
        t0 = time.time()
        tr_loss, tr_acc, _ = run_epoch(model, train_dl, criterion, device, optimizer, scheduler, scaler)
        va_loss, va_acc, va_f1 = run_epoch(model, val_dl, criterion, device)
        stats = EpochStats(epoch + 1, tr_loss, tr_acc, va_loss, va_acc, va_f1)
        history.append(asdict(stats))
        print(
            f"ep {stats.epoch:02d} | train loss {tr_loss:.3f} acc {tr_acc:.3f} "
            f"| val loss {va_loss:.3f} acc {va_acc:.3f} f1 {va_f1:.3f} | {time.time() - t0:.0f}s"
        )
        if va_f1 > best_f1:
            best_f1 = va_f1
            save_best(best_path, model, CLASSES, args.img_size)
            print("  saved best")
        torch.save(
            {
                "model": model.state_dict(), "opt": optimizer.state_dict(),
                "sched": scheduler.state_dict(), "scaler": scaler.state_dict(),
                "epoch": epoch, "epochs": args.epochs, "best_f1": best_f1, "history": history,
            },
            last_path,
        )
        pd.DataFrame(history).to_csv(args.out / "history.csv", index=False)

    print(f"done, best val macro F1 {best_f1:.4f} -> {best_path}")


if __name__ == "__main__":
    main()
