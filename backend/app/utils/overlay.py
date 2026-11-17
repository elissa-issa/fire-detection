import numpy as np
import numpy.typing as npt
from PIL import Image

OVERLAY_COLOR: tuple[int, int, int] = (255, 0, 0)
OVERLAY_ALPHA: float = 0.45


def mask_overlay(
    image: Image.Image,
    mask: npt.NDArray[np.bool_],
    color: tuple[int, int, int] = OVERLAY_COLOR,
    alpha: float = OVERLAY_ALPHA,
) -> Image.Image:
    base = np.asarray(image.convert("RGB"), dtype=np.float32)
    tint = np.array(color, dtype=np.float32)
    blended = base.copy()
    blended[mask] = (1.0 - alpha) * base[mask] + alpha * tint
    return Image.fromarray(blended.clip(0, 255).astype(np.uint8), mode="RGB")


def mask_area_percent(mask: npt.NDArray[np.bool_]) -> float:
    return float(mask.mean() * 100.0) if mask.size else 0.0
