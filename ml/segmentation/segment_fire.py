"""
segment_fire.py - run the trained U-Net on a new photo: fire mask, red overlay and burning area.

Used by the backend:
    from ml.segmentation.segment_fire import FireSegmenter
    segmenter = FireSegmenter()                      # load the model ONCE when the server starts
    result = segmenter.predict(image_bytes)          # for every uploaded photo
    result = segmenter.predict(image_bytes, altitude_m=60, camera="phantom3")   # + area in m2
    result = segmenter.predict(image_bytes, fire_boxes=yolo_fire_boxes)          # keep fire near YOLO boxes
        yolo_fire_boxes = [(x1, y1, x2, y2), ...] in pixels of the uploaded photo (YOLO "fire" boxes)

result is a dict:
    mask          numpy uint8 (H, W), 255 = fire, 0 = not fire   (same size as the photo)
    overlay       numpy uint8 (H, W, 3) RGB, the photo with fire painted red
    fire_pixels   number of fire pixels
    area_percent  % of the image that is fire
    area_m2       burning area in m2, or None if altitude / camera are not given
    severity      "none", "low", "medium" or "high" (a simple rule on area_m2 / area_percent)
    overlay_png   the overlay encoded as PNG bytes (ready to send to the frontend)

Test from the command line (inside ml/segmentation, with (.venv) active):
    python segment_fire.py some_photo.jpg
    python segment_fire.py some_drone_photo.jpg --altitude 60 --camera phantom3
It prints the area and saves  <photo>_overlay.png  and  <photo>_mask.png  in ml/segmentation/outputs/

How it works
    - fine view  : photo (long side <= 1920 px) cut into overlapping 512x512 tiles -> finds small fires
    - coarse view: whole photo fitted into 512x512 (like BoWFire in training) -> gives the full shape of big flames
    - "combined" (default for normal photos): the fine view decides WHERE there is fire; coarse regions are
      added only if they touch a fine detection, so the coarse view cannot create new false alarms
    - drone photos (altitude/camera given, or >= 2500 px): fine view only, like FLAME in training
    - optional fire_boxes from YOLO: both views may add fire freely, but only inside/near the YOLO fire
      boxes (enlarged by 15%); everything outside the boxes is removed
    - the U-Net gives every pixel a fire probability; > 0.5 = fire

Area in m2 (approximate)
    Each pixel covers (GSD)^2 square metres on the ground, where
        GSD = altitude * sensor_width / (focal_length * image_width_px)     [metres per pixel]
    This assumes the camera points straight down over flat ground. For tilted (oblique) views,
    such as many FLAME frames, the m2 value is only a rough estimate; the % of image is always exact.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np
import torch
import segmentation_models_pytorch as smp

TILE = 512
STRIDE = 384                 # 128 px overlap between neighbouring tiles
MAX_SIDE = 1920              # FLAME frames were halved from 3840 to 1920 during training
DRONE_MIN_SIDE = 2500        # in "auto" mode, photos at least this big are treated as drone frames
BOX_MARGIN = 0.15            # fire_boxes are enlarged by 15% of their size before filtering
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

# Fire severity: below MEDIUM = "low", from MEDIUM to HIGH (both included) = "medium", above HIGH = "high"
SEVERITY_MEDIUM_M2 = 100.0         # used when the burning area in m2 is known
SEVERITY_HIGH_M2 = 1000.0
SEVERITY_MEDIUM_PERCENT = 1.0      # used otherwise (% of the image)
SEVERITY_HIGH_PERCENT = 10.0

DEFAULT_WEIGHTS = Path(__file__).resolve().parents[2] / "backend" / "weights" / "unet_best.pth"

# Camera presets: (sensor width in mm, focal length in mm)
CAMERAS = {
    "phantom3": (6.17, 3.61),         # DJI Phantom 3 Pro / Advanced (1/2.3" sensor)
    "zenmuse_x4s": (13.2, 8.8),       # DJI Zenmuse X4S (1" sensor)
    "mavic3": (17.3, 12.29),          # DJI Mavic 3 (4/3" sensor)
}


# ---------------------------------------------------------------- image helpers
def read_image(source) -> np.ndarray:
    """Path, bytes or numpy array -> RGB uint8 array."""
    if isinstance(source, np.ndarray):
        img = source
        if img.ndim == 2:
            img = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
        elif img.shape[2] == 4:
            img = img[..., :3]
        return np.ascontiguousarray(img.astype(np.uint8))
    if isinstance(source, (bytes, bytearray)):
        data = np.frombuffer(source, dtype=np.uint8)
    else:
        data = np.fromfile(str(source), dtype=np.uint8)
    bgr = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError("Could not read the image (unsupported or corrupted file).")
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def tile_starts(length: int, tile: int = TILE, stride: int = STRIDE):
    if length <= tile:
        return [0]
    starts = list(range(0, length - tile, stride))
    starts.append(length - tile)
    return starts


def predict_probability(img_rgb: np.ndarray, run_batch, batch_size: int = 4) -> np.ndarray:
    """Tile the image, run `run_batch` (N,3,512,512 float32 -> N,512,512 probabilities), stitch back.
    Returns a float32 probability map with the same height/width as img_rgb."""
    h, w = img_rgb.shape[:2]
    ph, pw = max(h, TILE), max(w, TILE)
    padded = np.zeros((ph, pw, 3), dtype=np.uint8)          # black padding, like BoWFire in training
    padded[:h, :w] = img_rgb
    norm = ((padded.astype(np.float32) / 255.0 - MEAN) / STD).transpose(2, 0, 1)

    prob_sum = np.zeros((ph, pw), dtype=np.float32)
    count = np.zeros((ph, pw), dtype=np.float32)
    coords = [(y, x) for y in tile_starts(ph) for x in tile_starts(pw)]
    for i in range(0, len(coords), batch_size):
        chunk = coords[i:i + batch_size]
        batch = np.stack([norm[:, y:y + TILE, x:x + TILE] for y, x in chunk])
        probs = run_batch(batch)
        for (y, x), p in zip(chunk, probs):
            prob_sum[y:y + TILE, x:x + TILE] += p
            count[y:y + TILE, x:x + TILE] += 1
    return (prob_sum / np.maximum(count, 1))[:h, :w]


def fit_to_square(img_rgb: np.ndarray, size: int = TILE):
    """Resize so the long side = size, centre it on a black size x size canvas (as in training)."""
    h, w = img_rgb.shape[:2]
    s = size / max(h, w)
    nw, nh = max(1, round(w * s)), max(1, round(h * s))
    small = cv2.resize(img_rgb, (nw, nh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    canvas = np.zeros((size, size, 3), dtype=np.uint8)
    y0, x0 = (size - nh) // 2, (size - nw) // 2
    canvas[y0:y0 + nh, x0:x0 + nw] = small
    return canvas, (y0, x0, nh, nw)


def combine_views(fine: np.ndarray, coarse: np.ndarray) -> np.ndarray:
    """fine = mask from full-size tiles, coarse = mask from the shrunk photo (both boolean, same size).
    Keep everything the fine view found, plus every coarse region that touches a fine detection.
    Coarse regions with no fine detection at all are ignored (no new false alarms)."""
    if not coarse.any():
        return fine
    n, labels = cv2.connectedComponents(coarse.astype(np.uint8))
    touched = np.unique(labels[fine & coarse])
    touched = touched[touched > 0]
    return fine | np.isin(labels, touched)


def box_region(shape, boxes, margin: float = 0.15) -> np.ndarray:
    """Boolean mask that is True inside the given boxes, each enlarged by `margin` of its size."""
    h, w = shape[:2]
    keep = np.zeros((h, w), dtype=bool)
    for x1, y1, x2, y2 in boxes:
        mx, my = margin * (x2 - x1), margin * (y2 - y1)
        xa, ya = max(0, int(x1 - mx)), max(0, int(y1 - my))
        xb, yb = min(w, int(np.ceil(x2 + mx))), min(h, int(np.ceil(y2 + my)))
        keep[ya:yb, xa:xb] = True
    return keep


def make_overlay(img_rgb: np.ndarray, mask: np.ndarray, color=(255, 0, 0), alpha=0.55) -> np.ndarray:
    out = img_rgb.copy()
    m = mask > 0
    out[m] = ((1 - alpha) * out[m] + alpha * np.array(color)).astype(np.uint8)
    contours, _ = cv2.findContours((mask > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    thickness = max(1, round(max(img_rgb.shape[:2]) / 500))
    cv2.drawContours(out, contours, -1, color, thickness)
    return out


def ground_sampling_distance(image_width_px: int, altitude_m: float,
                             focal_length_mm: float, sensor_width_mm: float) -> float:
    """Metres on the ground covered by one pixel (camera pointing straight down)."""
    return altitude_m * sensor_width_mm / (focal_length_mm * image_width_px)


def area_m2(fire_pixels: int, image_width_px: int, altitude_m: float,
            focal_length_mm: float, sensor_width_mm: float) -> float:
    gsd = ground_sampling_distance(image_width_px, altitude_m, focal_length_mm, sensor_width_mm)
    return fire_pixels * gsd * gsd


def severity(area_percent: float, area_m2: float | None = None) -> str:
    """Fire severity level: "none", "low", "medium" or "high".
    Uses the real area (m2) when it is known, otherwise the % of the image that is fire."""
    if area_percent == 0:
        return "none"
    if area_m2 is not None:
        value, medium, high = area_m2, SEVERITY_MEDIUM_M2, SEVERITY_HIGH_M2
    else:
        value, medium, high = area_percent, SEVERITY_MEDIUM_PERCENT, SEVERITY_HIGH_PERCENT
    if value < medium:
        return "low"
    return "medium" if value <= high else "high"


def encode_png(img_rgb: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR) if img_rgb.ndim == 3 else img_rgb)
    if not ok:
        raise RuntimeError("PNG encoding failed")
    return buf.tobytes()


# ---------------------------------------------------------------- the model
class FireSegmenter:
    def __init__(self, weights: str | Path = DEFAULT_WEIGHTS, device: str | None = None, threshold: float = 0.5):
        weights = Path(weights)
        if not weights.exists():
            raise FileNotFoundError(f"Model file not found: {weights}\n"
                                    "Download unet_best.pth from the team Drive into backend/weights/.")
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        ck = torch.load(weights, map_location="cpu", weights_only=True)
        state = ck["model"] if isinstance(ck, dict) and "model" in ck else ck
        encoder = ck.get("encoder", "resnet34") if isinstance(ck, dict) else "resnet34"
        self.model = smp.Unet(encoder_name=encoder, encoder_weights=None, in_channels=3, classes=1)
        self.model.load_state_dict(state)
        self.model.to(self.device).eval()
        self.threshold = threshold

    @torch.inference_mode()
    def _run_batch(self, batch: np.ndarray) -> np.ndarray:
        x = torch.from_numpy(batch).to(self.device)
        with torch.autocast(device_type=self.device.type, enabled=self.device.type == "cuda"):
            logits = self.model(x)
        return torch.sigmoid(logits.float())[:, 0].cpu().numpy()

    def _predict_drone(self, img: np.ndarray) -> np.ndarray:
        """Like FLAME in training: shrink so the long side is <= 1920, then overlapping 512 tiles."""
        h, w = img.shape[:2]
        scale = min(1.0, MAX_SIDE / max(h, w))
        work = cv2.resize(img, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA) \
            if scale < 1 else img
        prob = predict_probability(work, self._run_batch)
        if scale < 1:
            prob = cv2.resize(prob, (w, h), interpolation=cv2.INTER_LINEAR)
        return prob

    def _predict_ground(self, img: np.ndarray) -> np.ndarray:
        """Like BoWFire in training: fit the whole photo into 512x512 (centred, black padding)."""
        canvas, (y0, x0, nh, nw) = fit_to_square(img, TILE)
        prob = predict_probability(canvas, self._run_batch)[y0:y0 + nh, x0:x0 + nw]
        h, w = img.shape[:2]
        return cv2.resize(prob, (w, h), interpolation=cv2.INTER_LINEAR)

    def predict(self, image, altitude_m: float | None = None, camera: str | None = None,
                focal_length_mm: float | None = None, sensor_width_mm: float | None = None,
                mode: str = "auto", fire_boxes=None, box_margin: float = BOX_MARGIN) -> dict:
        """
        mode
            "drone"     full-size tiles only (aerial photos)
            "ground"    whole photo shrunk to 512 only
            "combined"  full-size tiles decide WHERE fire is; the shrunk view only completes the
                        shape of fires the tiles already found (catches small AND big flames)
            "auto"      drone if altitude/camera is given or the photo is very large, else combined
        fire_boxes
            optional list of (x1, y1, x2, y2) fire boxes from the detector (YOLO), in pixels of this photo.
            If given, only fire inside or near these boxes is kept (removes fire-coloured false alarms
            such as autumn leaves far from the real fire). None = no filtering.
        """
        img = read_image(image)
        h, w = img.shape[:2]
        if mode == "auto":
            mode = "drone" if (altitude_m or camera or max(h, w) >= DRONE_MIN_SIDE) else "combined"
        if mode not in ("drone", "ground", "combined"):
            raise ValueError('mode must be "auto", "drone", "ground" or "combined"')

        if mode == "ground":
            mask = self._predict_ground(img) > self.threshold
        else:
            mask = self._predict_drone(img) > self.threshold
            if mode == "combined":
                coarse = self._predict_ground(img) > self.threshold
                if fire_boxes is not None:
                    # YOLO already says where the fire is: both views may add fire freely,
                    # and everything outside the boxes is removed just below
                    mask = mask | coarse
                else:
                    # no boxes: careful rule, the coarse view only completes fires the fine view found
                    mask = combine_views(mask, coarse)
        if fire_boxes is not None:
            mask &= box_region(mask.shape, fire_boxes, box_margin)
        mask = np.where(mask, 255, 0).astype(np.uint8)

        fire_pixels = int((mask > 0).sum())
        result = {
            "mode": mode,
            "mask": mask,
            "fire_pixels": fire_pixels,
            "area_percent": 100.0 * fire_pixels / (h * w),
            "area_m2": None,
        }

        if camera and camera in CAMERAS:
            sensor_width_mm, focal_length_mm = sensor_width_mm or CAMERAS[camera][0], \
                focal_length_mm or CAMERAS[camera][1]
        if altitude_m and focal_length_mm and sensor_width_mm:
            result["area_m2"] = area_m2(fire_pixels, w, altitude_m, focal_length_mm, sensor_width_mm)

        result["severity"] = severity(result["area_percent"], result["area_m2"])

        result["overlay"] = make_overlay(img, mask)
        result["overlay_png"] = encode_png(result["overlay"])
        return result


# ---------------------------------------------------------------- command-line test
IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def side_by_side(img_rgb: np.ndarray, overlay: np.ndarray, label: str) -> np.ndarray:
    """Original | overlay, with a text bar on top (for quick visual checks)."""
    pair = np.hstack([img_rgb, overlay])
    scale = min(1.0, 1600 / pair.shape[1])
    if scale < 1:
        pair = cv2.resize(pair, (round(pair.shape[1] * scale), round(pair.shape[0] * scale)),
                          interpolation=cv2.INTER_AREA)
    bar = np.full((40, pair.shape[1], 3), 255, np.uint8)
    cv2.putText(bar, label, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2, cv2.LINE_AA)
    return np.vstack([bar, pair])


def main():
    ap = argparse.ArgumentParser(description="Segment fire in a photo (or every photo in a folder) with the trained U-Net.")
    ap.add_argument("image", type=Path, help="a photo, or a folder of photos")
    ap.add_argument("--weights", type=Path, default=DEFAULT_WEIGHTS)
    ap.add_argument("--altitude", type=float, help="drone height above the ground, in metres")
    ap.add_argument("--camera", choices=sorted(CAMERAS), help="drone camera preset")
    ap.add_argument("--focal", type=float, help="focal length in mm (instead of --camera)")
    ap.add_argument("--sensor", type=float, help="sensor width in mm (instead of --camera)")
    ap.add_argument("--mode", choices=["auto", "combined", "drone", "ground"], default="auto",
                    help="combined = both views (default for normal photos), drone = full-size tiles only, "
                         "ground = shrunk photo only (default: auto)")
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "outputs")
    args = ap.parse_args()

    if args.image.is_dir():
        photos = sorted(p for p in args.image.iterdir() if p.suffix.lower() in IMG_EXTS)
        if not photos:
            raise SystemExit(f"No photos found in {args.image}")
    elif args.image.exists():
        photos = [args.image]
    else:
        raise SystemExit(f"File not found: {args.image}\nTip: right-click the photo -> Copy as path, and paste it.")

    seg = FireSegmenter(args.weights)
    print(f"Model loaded on {seg.device}\n")
    args.out.mkdir(parents=True, exist_ok=True)

    print(f"{'photo':<34}{'mode':<8}{'fire %':>8}{'m2':>10}{'severity':>10}")
    print("-" * 70)
    for photo in photos:
        try:
            r = seg.predict(photo, altitude_m=args.altitude, camera=args.camera,
                            focal_length_mm=args.focal, sensor_width_mm=args.sensor, mode=args.mode)
        except ValueError as e:
            print(f"{photo.name[:33]:<34}skipped: {e}")
            continue
        m2 = f"{r['area_m2']:,.1f}" if r["area_m2"] is not None else "-"
        print(f"{photo.name[:33]:<34}{r['mode']:<8}{r['area_percent']:>7.2f}%{m2:>10}{r['severity']:>10}")
        (args.out / f"{photo.stem}_overlay.png").write_bytes(r["overlay_png"])
        (args.out / f"{photo.stem}_mask.png").write_bytes(encode_png(r["mask"]))
        label = f"{photo.name}   fire: {r['area_percent']:.2f}%   mode: {r['mode']}"
        (args.out / f"{photo.stem}_compare.png").write_bytes(
            encode_png(side_by_side(read_image(photo), r["overlay"], label)))

    print(f"\nResults saved in {args.out}  (open the *_compare.png files: original | overlay)")
    if args.altitude is None:
        print("m2 not computed: add --altitude and --camera for drone photos.")


if __name__ == "__main__":
    main()
