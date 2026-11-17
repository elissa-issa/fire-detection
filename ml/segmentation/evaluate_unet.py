"""
evaluate_unet.py - final evaluation of the trained U-Net on the TEST set (never seen during training).

Outputs (in the folder results/):
  metrics.txt            IoU, Dice/F1, precision, recall, pixel accuracy - for FLAME, BoWFire and all
  metrics.csv            the same numbers as a table (easy to paste into the report)
  confusion_matrix.png   pixel-level confusion matrix (fire / not fire)
  training_curves.png    loss and IoU per epoch, from runs/train_log.csv
  examples/              image | real mask | predicted mask | overlay  (best, typical and worst cases)

Usage (Segmentation folder, (.venv) active):
  pip install matplotlib
  python evaluate_unet.py
"""

import argparse
import csv
from pathlib import Path

import cv2
import numpy as np
import torch
import segmentation_models_pytorch as smp

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from train_unet import FireSegDataset, imread, MEAN, STD

THRESH = 0.5


def metrics_from(tp, fp, fn, tn):
    tp, fp, fn, tn = map(float, (tp, fp, fn, tn))
    safe = lambda a, b: a / b if b else 1.0
    return {
        "IoU": safe(tp, tp + fp + fn),
        "Dice (F1)": safe(2 * tp, 2 * tp + fp + fn),
        "Precision": safe(tp, tp + fp),
        "Recall": safe(tp, tp + fn),
        "Pixel accuracy": safe(tp + tn, tp + fp + fn + tn),
    }


def overlay(rgb, mask, color=(255, 0, 0)):
    out = rgb.copy()
    m = mask > 0
    out[m] = (0.45 * out[m] + 0.55 * np.array(color)).astype(np.uint8)
    return out


def save_example(path, rgb, gt, pred, title):
    fig, ax = plt.subplots(1, 4, figsize=(16, 4.4))
    for a, im, t in zip(ax, [rgb, gt, pred, overlay(rgb, pred)],
                        ["Image", "Real mask", "Predicted mask", "Prediction overlay"]):
        if im.ndim == 2:
            a.imshow(im, cmap="gray", vmin=0, vmax=1)
        else:
            a.imshow(im)
        a.set_title(t); a.axis("off")
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def plot_curves(log_path: Path, out_path: Path):
    if not log_path.exists():
        return False
    rows = list(csv.DictReader(open(log_path)))
    if not rows:
        return False
    ep = [int(r["epoch"]) for r in rows]
    f = lambda k: [float(r[k]) for r in rows]
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.5))
    ax[0].plot(ep, f("train_loss"), label="train loss")
    ax[0].plot(ep, f("val_loss"), label="val loss")
    ax[0].set_xlabel("epoch"); ax[0].set_ylabel("Dice + BCE loss"); ax[0].set_title("Loss"); ax[0].legend()
    ax[1].plot(ep, f("iou_flame"), label="val IoU FLAME")
    ax[1].plot(ep, f("iou_bowfire"), label="val IoU BoWFire")
    ax[1].plot(ep, f("iou_all"), label="val IoU all")
    ax[1].set_xlabel("epoch"); ax[1].set_ylabel("IoU"); ax[1].set_ylim(0, 1); ax[1].set_title("Validation IoU")
    ax[1].legend()
    for a in ax:
        a.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=120)
    plt.close(fig)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data/seg"))
    ap.add_argument("--model", type=Path, default=Path("models/unet_best.pth"))
    ap.add_argument("--out", type=Path, default=Path("results"))
    ap.add_argument("--batch", type=int, default=8)
    args = ap.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    ck = torch.load(args.model, map_location=device, weights_only=False)
    model = smp.Unet(encoder_name=ck.get("encoder", "resnet34"), encoder_weights=None, in_channels=3, classes=1)
    model.load_state_dict(ck["model"])
    model.to(device).eval()
    print(f"Loaded {args.model} (saved at epoch {ck.get('epoch', '?')}) on {device}")

    ds = FireSegDataset(args.data / "test")
    loader = torch.utils.data.DataLoader(ds, batch_size=args.batch, shuffle=False, num_workers=0)
    print(f"Test images: {len(ds)}")

    counts = {k: np.zeros(4, dtype=np.int64) for k in ("FLAME", "BoWFire", "All")}  # tp fp fn tn
    per_image = []  # (index, iou, has_fire)
    idx = 0
    with torch.no_grad():
        for img, mask, is_bow in loader:
            with torch.autocast(device_type=device.type, enabled=device.type == "cuda"):
                logits = model(img.to(device))
            pred = (torch.sigmoid(logits.float()) > THRESH).cpu().numpy()[:, 0]
            gt = mask.numpy()[:, 0] > 0.5
            for j in range(pred.shape[0]):
                p, g = pred[j], gt[j]
                c = np.array([(p & g).sum(), (p & ~g).sum(), (~p & g).sum(), (~p & ~g).sum()])
                key = "BoWFire" if is_bow[j] else "FLAME"
                counts[key] += c
                counts["All"] += c
                if g.any() or p.any():
                    iou = c[0] / max(c[0] + c[1] + c[2], 1)
                    per_image.append((idx, iou, bool(g.any())))
                idx += 1

    args.out.mkdir(exist_ok=True)
    results = {k: metrics_from(*v) for k, v in counts.items()}
    names = list(next(iter(results.values())).keys())

    lines = [f"U-Net test results ({args.model}, threshold {THRESH})", "=" * 60,
             f"{'Metric':<16}" + "".join(f"{k:>12}" for k in results)]
    for n in names:
        lines.append(f"{n:<16}" + "".join(f"{results[k][n]:>12.4f}" for k in results))
    lines.append("")
    lines.append("Pixel counts (All):  TP={}  FP={}  FN={}  TN={}".format(*counts["All"]))
    text = "\n".join(lines)
    (args.out / "metrics.txt").write_text(text + "\n")
    with open(args.out / "metrics.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["metric"] + list(results))
        for n in names:
            w.writerow([n] + [f"{results[k][n]:.4f}" for k in results])
    print("\n" + text)

    # confusion matrix (pixels, normalised per true class)
    tp, fp, fn, tn = counts["All"]
    cm = np.array([[tn, fp], [fn, tp]], dtype=float)
    cmn = cm / cm.sum(axis=1, keepdims=True)
    fig, ax = plt.subplots(figsize=(5, 4.4))
    ax.imshow(cmn, cmap="Blues", vmin=0, vmax=1)
    labels = ["Not fire", "Fire"]
    ax.set_xticks([0, 1], labels); ax.set_yticks([0, 1], labels)
    ax.set_xlabel("Predicted"); ax.set_ylabel("Real")
    for i in range(2):
        for j in range(2):
            ax.text(j, i, f"{cmn[i, j]:.1%}\n({int(cm[i, j]):,} px)", ha="center", va="center",
                    color="white" if cmn[i, j] > 0.5 else "black")
    ax.set_title("Pixel confusion matrix (test)")
    fig.tight_layout(); fig.savefig(args.out / "confusion_matrix.png", dpi=120); plt.close(fig)

    if plot_curves(Path("runs/train_log.csv"), args.out / "training_curves.png"):
        print(f"Training curves saved to {args.out / 'training_curves.png'}")

    # example images: best, middle and worst images that contain fire, plus BoWFire ones
    ex_dir = args.out / "examples"
    ex_dir.mkdir(exist_ok=True)
    fire_imgs = sorted([t for t in per_image if t[2]], key=lambda t: t[1])
    picks = []
    if fire_imgs:
        n = len(fire_imgs)
        picks += [("worst", t) for t in fire_imgs[:3]]
        picks += [("typical", t) for t in fire_imgs[n // 2 - 1:n // 2 + 2]]
        picks += [("best", t) for t in fire_imgs[-3:]]
    bow = [t for t in per_image if ds.sources[t[0]] == "bowfire"][:4]
    picks += [("bowfire", t) for t in bow]
    for label, (i, iou, _) in picks:
        rgb = cv2.cvtColor(imread(ds.images[i]), cv2.COLOR_BGR2RGB)
        gt = (imread(ds.mask_dir / (ds.images[i].stem + ".png"), cv2.IMREAD_GRAYSCALE) > 127).astype(np.uint8)
        x = torch.from_numpy(((rgb.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1)[None].copy())
        with torch.no_grad():
            pr = (torch.sigmoid(model(x.to(device)).float()) > THRESH).cpu().numpy()[0, 0].astype(np.uint8)
        save_example(ex_dir / f"{label}_{ds.images[i].stem}.png", rgb, gt, pr,
                     f"{label}: {ds.images[i].stem}   IoU = {iou:.3f}")
    print(f"Example images saved to {ex_dir}")
    print(f"\nAll results are in the '{args.out}' folder.")


if __name__ == "__main__":
    main()
