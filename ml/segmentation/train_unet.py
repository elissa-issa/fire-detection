"""
train_unet.py - train a U-Net (ResNet34 encoder, ImageNet weights) to segment fire.

Reads the data made by prep_segmentation.py:
    data/seg/train|val/images/*.jpg   and   data/seg/train|val/masks/*.png  (0 = not fire, 255 = fire)

What it does
  - augments training images (flip, small rotate/zoom, brightness, colour)
  - oversamples BoWFire so it is ~20% of each epoch (it is only 1.5% of the data)
  - loss = Dice + BCE (Dice copes with fire being a tiny part of most images)
  - mixed precision on the GPU (faster, less memory)
  - after every epoch: IoU / Dice / precision / recall on val, for FLAME and BoWFire separately
  - keeps the best model (by the average of FLAME IoU and BoWFire IoU) in models/unet_best.pth
  - saves models/unet_last.pth every epoch, so you can continue with --resume if it stops
  - writes runs/train_log.csv (one row per epoch) for the report's training curves

Usage (VS Code terminal, inside the Segmentation folder, with (.venv) active):
    python train_unet.py                      # default: 30 epochs, batch 8
    python train_unet.py --epochs 40
    python train_unet.py --resume             # continue after an interruption
    python train_unet.py --batch 4            # if you get "CUDA out of memory"
"""

import argparse
import csv
import random
import time
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler

import albumentations as A
import segmentation_models_pytorch as smp

MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)  # ImageNet statistics,
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)   # needed by the pretrained encoder


def imread(path, flags=cv2.IMREAD_COLOR):
    return cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), flags)


class FireSegDataset(Dataset):
    def __init__(self, split_dir: Path, augment=None):
        self.images = sorted((split_dir / "images").glob("*.jpg"))
        if not self.images:
            raise SystemExit(f"No images found in {split_dir / 'images'} - run prep_segmentation.py first.")
        self.mask_dir = split_dir / "masks"
        self.augment = augment
        self.sources = ["bowfire" if p.name.startswith("bowfire") else "flame" for p in self.images]

    def __len__(self):
        return len(self.images)

    def __getitem__(self, i):
        img = cv2.cvtColor(imread(self.images[i]), cv2.COLOR_BGR2RGB)
        mask = imread(self.mask_dir / (self.images[i].stem + ".png"), cv2.IMREAD_GRAYSCALE)
        mask = (mask > 127).astype(np.uint8)
        if self.augment is not None:
            out = self.augment(image=img, mask=mask)
            img, mask = out["image"], out["mask"]
        img = (img.astype(np.float32) / 255.0 - MEAN) / STD
        img = torch.from_numpy(img.transpose(2, 0, 1).copy())
        mask = torch.from_numpy(mask[None].astype(np.float32).copy())
        return img, mask, int(self.sources[i] == "bowfire")


def train_augment():
    return A.Compose([
        A.HorizontalFlip(p=0.5),
        A.Affine(scale=(0.9, 1.1), rotate=(-15, 15), translate_percent=(-0.05, 0.05), p=0.5),
        A.RandomBrightnessContrast(brightness_limit=0.2, contrast_limit=0.2, p=0.5),
        A.HueSaturationValue(hue_shift_limit=5, sat_shift_limit=15, val_shift_limit=10, p=0.3),
    ])


def new_counts():
    return {k: np.zeros(3, dtype=np.int64) for k in ("flame", "bowfire", "all")}  # TP, FP, FN


def scores(c):
    tp, fp, fn = (float(x) for x in c)
    return {
        "iou": tp / (tp + fp + fn) if tp + fp + fn else 1.0,
        "dice": 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 1.0,
        "precision": tp / (tp + fp) if tp + fp else 1.0,
        "recall": tp / (tp + fn) if tp + fn else 1.0,
    }


@torch.no_grad()
def evaluate(model, loader, loss_fn, device, use_amp):
    model.eval()
    counts, total_loss, n = new_counts(), 0.0, 0
    for img, mask, is_bow in loader:
        img, mask = img.to(device, non_blocking=True), mask.to(device, non_blocking=True)
        with torch.autocast(device_type=device.type, enabled=use_amp):
            logits = model(img)
        total_loss += loss_fn(logits.float(), mask).item() * img.size(0)
        n += img.size(0)
        pred = logits > 0  # same as probability > 0.5
        gt = mask > 0.5
        tp = (pred & gt).flatten(1).sum(1).cpu().numpy()
        fp = (pred & ~gt).flatten(1).sum(1).cpu().numpy()
        fn = (~pred & gt).flatten(1).sum(1).cpu().numpy()
        for j, b in enumerate(is_bow.tolist()):
            key = "bowfire" if b else "flame"
            counts[key] += (tp[j], fp[j], fn[j])
            counts["all"] += (tp[j], fp[j], fn[j])
    return total_loss / max(n, 1), {k: scores(v) for k, v in counts.items()}


def main():
    ap = argparse.ArgumentParser(description="Train a U-Net for fire segmentation.")
    ap.add_argument("--data", type=Path, default=Path("data/seg"))
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--bowfire-share", type=float, default=0.2, help="share of each epoch from BoWFire (default 0.2)")
    ap.add_argument("--patience", type=int, default=8, help="stop if val does not improve for this many epochs")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--resume", action="store_true", help="continue from models/unet_last.pth")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    random.seed(args.seed); np.random.seed(args.seed); torch.manual_seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if device.type == "cuda":
        print(f"Using GPU: {torch.cuda.get_device_name(0)}")
        torch.backends.cudnn.benchmark = True
    else:
        print("WARNING: no GPU found - training on CPU will be extremely slow. Check the PyTorch install.")
    use_amp = device.type == "cuda"

    train_ds = FireSegDataset(args.data / "train", augment=train_augment())
    val_ds = FireSegDataset(args.data / "val")
    n_bow = sum(s == "bowfire" for s in train_ds.sources)
    n_flame = len(train_ds) - n_bow
    print(f"Train: {n_flame} FLAME + {n_bow} BoWFire   |   Val: {len(val_ds)}")

    # oversampling: give BoWFire images a bigger chance of being picked
    if n_bow and n_flame:
        w_bow, w_flame = args.bowfire_share / n_bow, (1 - args.bowfire_share) / n_flame
        weights = [w_bow if s == "bowfire" else w_flame for s in train_ds.sources]
        sampler = WeightedRandomSampler(weights, num_samples=len(train_ds), replacement=True)
    else:
        sampler = None
    loader_kw = dict(num_workers=args.workers, pin_memory=device.type == "cuda",
                     persistent_workers=args.workers > 0)
    train_dl = DataLoader(train_ds, batch_size=args.batch, sampler=sampler, shuffle=sampler is None,
                          drop_last=True, **loader_kw)
    val_dl = DataLoader(val_ds, batch_size=args.batch, shuffle=False, **loader_kw)

    model = smp.Unet(encoder_name="resnet34", encoder_weights="imagenet", in_channels=3, classes=1).to(device)
    dice_loss = smp.losses.DiceLoss(mode="binary", from_logits=True)
    bce_loss = nn.BCEWithLogitsLoss()
    loss_fn = lambda logits, mask: dice_loss(logits, mask) + bce_loss(logits, mask)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    models_dir, runs_dir = Path("models"), Path("runs")
    models_dir.mkdir(exist_ok=True); runs_dir.mkdir(exist_ok=True)
    log_path = runs_dir / "train_log.csv"
    start_epoch, best, bad_epochs = 1, -1.0, 0
    if args.resume and (models_dir / "unet_last.pth").exists():
        ck = torch.load(models_dir / "unet_last.pth", map_location=device, weights_only=False)
        model.load_state_dict(ck["model"]); optimizer.load_state_dict(ck["optimizer"])
        scheduler.load_state_dict(ck["scheduler"]); scaler.load_state_dict(ck["scaler"])
        start_epoch, best, bad_epochs = ck["epoch"] + 1, ck["best"], ck["bad_epochs"]
        print(f"Resuming from epoch {start_epoch} (best so far {best:.4f})")
    elif log_path.exists():
        log_path.unlink()

    fields = ["epoch", "lr", "train_loss", "val_loss", "iou_all", "dice_all", "precision_all", "recall_all",
              "iou_flame", "iou_bowfire", "score", "minutes"]
    if not log_path.exists():
        with open(log_path, "w", newline="") as f:
            csv.writer(f).writerow(fields)

    for epoch in range(start_epoch, args.epochs + 1):
        t0 = time.time()
        model.train()
        run_loss, steps = 0.0, 0
        for step, (img, mask, _) in enumerate(train_dl, 1):
            img, mask = img.to(device, non_blocking=True), mask.to(device, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device_type=device.type, enabled=use_amp):
                logits = model(img)
            loss = loss_fn(logits.float(), mask)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            run_loss += loss.item(); steps += 1
            if step % 200 == 0:
                print(f"  epoch {epoch}  step {step}/{len(train_dl)}  loss {run_loss / steps:.4f}")
        scheduler.step()

        val_loss, s = evaluate(model, val_dl, loss_fn, device, use_amp)
        score = (s["flame"]["iou"] + s["bowfire"]["iou"]) / 2
        minutes = (time.time() - t0) / 60
        print(f"Epoch {epoch}/{args.epochs}  train loss {run_loss / max(steps, 1):.4f}  val loss {val_loss:.4f}  "
              f"IoU flame {s['flame']['iou']:.3f}  IoU bowfire {s['bowfire']['iou']:.3f}  "
              f"Dice {s['all']['dice']:.3f}  ({minutes:.1f} min)")

        with open(log_path, "a", newline="") as f:
            csv.writer(f).writerow([epoch, f"{optimizer.param_groups[0]['lr']:.2e}", f"{run_loss / max(steps, 1):.4f}",
                                    f"{val_loss:.4f}", f"{s['all']['iou']:.4f}", f"{s['all']['dice']:.4f}",
                                    f"{s['all']['precision']:.4f}", f"{s['all']['recall']:.4f}",
                                    f"{s['flame']['iou']:.4f}", f"{s['bowfire']['iou']:.4f}", f"{score:.4f}",
                                    f"{minutes:.1f}"])

        if score > best:
            best, bad_epochs = score, 0
            torch.save({"model": model.state_dict(), "encoder": "resnet34", "epoch": epoch, "val": s},
                       models_dir / "unet_best.pth")
            print(f"  -> new best model saved (score {best:.4f})")
        else:
            bad_epochs += 1

        torch.save({"model": model.state_dict(), "optimizer": optimizer.state_dict(),
                    "scheduler": scheduler.state_dict(), "scaler": scaler.state_dict(),
                    "epoch": epoch, "best": best, "bad_epochs": bad_epochs}, models_dir / "unet_last.pth")

        if bad_epochs >= args.patience:
            print(f"No improvement for {args.patience} epochs - stopping early.")
            break

    print(f"\nDone. Best model: models/unet_best.pth (score {best:.4f}). Training log: {log_path}")


if __name__ == "__main__":
    main()
