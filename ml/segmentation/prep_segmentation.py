"""
prep_segmentation.py - prepare FLAME + BoWFire for U-Net training.

What it does
  FLAME   (2,003 drone frames, 3840x2160, masks with values 0/1)
    - pairs image_N.jpg with image_N.png
    - shrinks each frame to half size (1920x1080) so the fire stays visible
    - cuts it into 12 slightly overlapping tiles of 512x512 (the fire is tiny, so tiles keep it big enough)
    - splits by BLOCKS of consecutive frames (neighbouring frames are near-identical,
      so a random split would leak almost-the-same image into val/test)
    - train keeps every tile with fire + a sample of empty tiles; val/test keep all tiles
  BoWFire (226 photos, masks named <name>_gt)
    - pairs fire000.png with fire000_gt.png
    - resizes to fit 512x512 without stretching, pads the rest with black
    - random 80/10/10 split, done separately for fire and not_fire images

Output
  <out>/train|val|test/images/*.jpg   and   <out>/train|val|test/masks/*.png (0 = not fire, 255 = fire)
  <out>/summary.txt   counts per split
  <out>/preview/      a few images with the mask drawn in red, to check by eye

Usage (Windows cmd, from the folder containing this script):
  pip install opencv-python numpy
  python prep_segmentation.py ^
     --flame-images "FLAME dataset\\Images" ^
     --flame-masks  "FLAME dataset\\Masks" ^
     --bowfire-img  "BoWFireDataset\\BoWFireDataset\\dataset\\img" ^
     --bowfire-gt   "BoWFireDataset\\BoWFireDataset\\dataset\\gt" ^
     --out seg
"""

import argparse
import random
import re
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

TILE = 512
IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp"}


# ---------- small helpers ----------
def imread(path: Path, flags=cv2.IMREAD_COLOR):
    """cv2.imread that also works with spaces / non-English characters in Windows paths."""
    data = np.fromfile(str(path), dtype=np.uint8)
    return cv2.imdecode(data, flags)


def imwrite(path: Path, img):
    path.parent.mkdir(parents=True, exist_ok=True)
    ext = path.suffix.lower()
    params = [cv2.IMWRITE_JPEG_QUALITY, 95] if ext in (".jpg", ".jpeg") else []
    ok, buf = cv2.imencode(ext, img, params)
    if not ok:
        raise RuntimeError(f"could not encode {path}")
    buf.tofile(str(path))


def to_binary(mask):
    """Any mask format -> uint8 with 0 / 255. FLAME uses 0/1, BoWFire uses 0/255."""
    if mask.ndim == 3:
        mask = mask.max(axis=2)
    thr = 0 if mask.max() <= 1 else 127
    return np.where(mask > thr, 255, 0).astype(np.uint8)


def number_in(name: str) -> int:
    m = re.findall(r"\d+", name)
    return int(m[-1]) if m else -1


def tile_starts(length: int, tile: int):
    """Start positions so tiles cover the whole length (last tile flush with the edge)."""
    if length <= tile:
        return [0]
    n = int(np.ceil(length / tile))
    return [round(i * (length - tile) / (n - 1)) for i in range(n)]


def pad_to_square(img, mask, size):
    h, w = img.shape[:2]
    s = size / max(h, w)
    nw, nh = max(1, round(w * s)), max(1, round(h * s))
    img = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)
    mask = cv2.resize(mask, (nw, nh), interpolation=cv2.INTER_NEAREST)
    out_i = np.zeros((size, size, 3), np.uint8)
    out_m = np.zeros((size, size), np.uint8)
    y0, x0 = (size - nh) // 2, (size - nw) // 2
    out_i[y0:y0 + nh, x0:x0 + nw] = img
    out_m[y0:y0 + nh, x0:x0 + nw] = mask
    return out_i, out_m


# ---------- FLAME ----------
def prep_flame(img_dir: Path, mask_dir: Path, out: Path, args, stats, previews):
    images = {number_in(p.stem): p for p in img_dir.rglob("*")
              if p.suffix.lower() in IMG_EXTS and not p.name.startswith(".")}
    masks = {number_in(p.stem): p for p in mask_dir.rglob("*")
             if p.suffix.lower() in IMG_EXTS and not p.name.startswith(".")}
    ids = sorted(set(images) & set(masks))
    if not ids:
        raise SystemExit(f"No FLAME image/mask pairs found.\n  images found: {len(images)} in {img_dir}\n"
                         f"  masks found: {len(masks)} in {mask_dir}\n"
                         "Check that the zips are extracted and the paths point to the right folders.")
    missing = sorted(set(images) ^ set(masks))
    print(f"FLAME: {len(images)} images, {len(masks)} masks, {len(ids)} pairs")
    if missing:
        print(f"  WARNING: {len(missing)} frames without a partner, skipped (e.g. {missing[:5]})")
    stats["flame_unpaired"] = len(missing)

    # block split: consecutive frames stay together
    blocks = [ids[i:i + args.block] for i in range(0, len(ids), args.block)]
    rng = random.Random(args.seed)
    order = list(range(len(blocks)))
    rng.shuffle(order)
    n_val = max(1, round(len(blocks) * 0.1))
    n_test = max(1, round(len(blocks) * 0.1))
    split_of = {}
    for rank, b in enumerate(order):
        split = "test" if rank < n_test else "val" if rank < n_test + n_val else "train"
        for i in blocks[b]:
            split_of[i] = split

    for k, i in enumerate(ids, 1):
        if k % 200 == 0:
            print(f"  {k}/{len(ids)}")
        img = imread(images[i])
        m = imread(masks[i], cv2.IMREAD_UNCHANGED)
        if img is None or m is None:
            stats["flame_unreadable"] += 1
            continue
        m = to_binary(m)
        if m.shape[:2] != img.shape[:2]:
            m = cv2.resize(m, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST)
        h, w = img.shape[:2]
        nw, nh = round(w * args.flame_scale), round(h * args.flame_scale)
        img = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)
        m = cv2.resize(m, (nw, nh), interpolation=cv2.INTER_NEAREST)

        split = split_of[i]
        for ty in tile_starts(nh, TILE):
            for tx in tile_starts(nw, TILE):
                ti = img[ty:ty + TILE, tx:tx + TILE]
                tm = m[ty:ty + TILE, tx:tx + TILE]
                has_fire = tm.any()
                if split == "train" and not has_fire and rng.random() > args.keep_empty:
                    stats[f"{split}_empty_tiles_dropped"] += 1
                    continue
                name = f"flame_{i:04d}_{ty}_{tx}"
                imwrite(out / split / "images" / f"{name}.jpg", ti)
                imwrite(out / split / "masks" / f"{name}.png", tm)
                stats[f"{split}_flame_tiles"] += 1
                stats[f"{split}_flame_fire_tiles"] += int(has_fire)
                if has_fire and len(previews) < 8 and rng.random() < 0.02:
                    previews.append((name, ti, tm))


# ---------- BoWFire ----------
def prep_bowfire(img_dir: Path, gt_dir: Path, out: Path, args, stats, previews):
    gts = {p.stem.lower().removesuffix("_gt"): p for p in gt_dir.rglob("*")
           if p.suffix.lower() in IMG_EXTS and not p.name.startswith(".")}
    pairs, missing = [], []
    for p in sorted(img_dir.rglob("*")):
        if p.suffix.lower() not in IMG_EXTS or p.name.startswith("."):
            continue
        g = gts.get(p.stem.lower())
        (pairs.append((p, g)) if g else missing.append(p.name))
    print(f"BoWFire: {len(pairs)} pairs" + (f", {len(missing)} images without mask (skipped)" if missing else ""))
    stats["bowfire_unpaired"] = len(missing)

    rng = random.Random(args.seed + 1)
    groups = {"fire": [], "not_fire": []}
    for p, g in pairs:
        groups["not_fire" if p.stem.lower().startswith("not") else "fire"].append((p, g))
    for kind, items in groups.items():
        rng.shuffle(items)
        n = len(items)
        n_test, n_val = round(n * 0.1), round(n * 0.1)
        for j, (p, g) in enumerate(items):
            split = "test" if j < n_test else "val" if j < n_test + n_val else "train"
            img, m = imread(p), imread(g, cv2.IMREAD_UNCHANGED)
            if img is None or m is None:
                stats["bowfire_unreadable"] += 1
                continue
            m = to_binary(m)
            if m.shape[:2] != img.shape[:2]:
                m = cv2.resize(m, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST)
            ti, tm = pad_to_square(img, m, TILE)
            name = f"bowfire_{p.stem}"
            imwrite(out / split / "images" / f"{name}.jpg", ti)
            imwrite(out / split / "masks" / f"{name}.png", tm)
            stats[f"{split}_bowfire_{kind}"] += 1
            if kind == "fire" and len(previews) < 12 and rng.random() < 0.05:
                previews.append((name, ti, tm))


def main():
    ap = argparse.ArgumentParser(description="Prepare FLAME + BoWFire for U-Net training.")
    ap.add_argument("--flame-images", type=Path, required=True)
    ap.add_argument("--flame-masks", type=Path, required=True)
    ap.add_argument("--bowfire-img", type=Path, required=True)
    ap.add_argument("--bowfire-gt", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("seg"))
    ap.add_argument("--flame-scale", type=float, default=0.5, help="shrink factor for FLAME frames (default 0.5)")
    ap.add_argument("--block", type=int, default=50, help="FLAME frames per split block (default 50)")
    ap.add_argument("--keep-empty", type=float, default=0.25,
                    help="share of FLAME train tiles WITHOUT fire to keep (default 0.25)")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    for p in (args.flame_images, args.flame_masks, args.bowfire_img, args.bowfire_gt):
        if not p.is_dir():
            raise SystemExit(f"Folder not found: {p}")
    if args.out.exists() and any(args.out.iterdir()):
        raise SystemExit(f"Output folder '{args.out}' is not empty; delete it or choose another --out.")

    stats, previews = Counter(), []
    prep_flame(args.flame_images, args.flame_masks, args.out, args, stats, previews)
    prep_bowfire(args.bowfire_img, args.bowfire_gt, args.out, args, stats, previews)

    for name, ti, tm in previews:
        over = ti.copy()
        over[tm > 0] = (0.4 * over[tm > 0] + 0.6 * np.array([0, 0, 255])).astype(np.uint8)
        imwrite(args.out / "preview" / f"{name}.jpg", np.hstack([ti, over]))

    lines = ["Segmentation data summary", "=" * 40]
    for split in ("train", "val", "test"):
        f, ff = stats[f"{split}_flame_tiles"], stats[f"{split}_flame_fire_tiles"]
        bf, bn = stats[f"{split}_bowfire_fire"], stats[f"{split}_bowfire_not_fire"]
        lines.append(f"{split:<5}  FLAME tiles {f:>5} ({ff} with fire)   BoWFire {bf} fire + {bn} not_fire"
                     f"   = {f + bf + bn} images")
    lines.append(f"\nFLAME empty train tiles dropped: {stats['train_empty_tiles_dropped']}")
    for k in ("flame_unpaired", "bowfire_unpaired", "flame_unreadable", "bowfire_unreadable"):
        if stats[k]:
            lines.append(f"WARNING {k}: {stats[k]}")
    summary = "\n".join(lines)
    (args.out / "summary.txt").write_text(summary + "\n")
    print("\n" + summary)
    print(f"\nDone. Check the images in {args.out / 'preview'} (left: image, right: mask in red).")


if __name__ == "__main__":
    main()
