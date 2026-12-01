from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
from PIL import Image

from app.config import BACKEND_DIR
from app.models.types import Segmentation
from app.utils.area import area_m2_from_percent


class UNetSegmenter:
    is_fake: bool = False

    def __init__(self, weights_path: Path, hfov_deg: float | None, vfov_deg: float | None) -> None:
        # Uvicorn starts from backend/, while the shared inference script lives in ml/.
        source = BACKEND_DIR.parent / "ml" / "segmentation" / "segment_fire.py"
        spec = spec_from_file_location("firescope_segment_fire", source)
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not locate the U-Net inference module at {source}")
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        self.severity = module.severity
        self.segmenter = module.FireSegmenter(weights_path)
        self.hfov_deg = hfov_deg
        self.vfov_deg = vfov_deg

    def predict(self, image: Image.Image, drone_height_m: float | None) -> Segmentation:
        result = self.segmenter.predict(np.asarray(image.convert("RGB")), altitude_m=drone_height_m)
        area_percent = result["area_percent"]
        area_m2 = None
        if self.hfov_deg is not None and self.vfov_deg is not None:
            area_m2 = area_m2_from_percent(area_percent, drone_height_m, self.hfov_deg, self.vfov_deg)
        return Segmentation(
            mask=result["mask"] > 0,
            overlay=Image.fromarray(result["overlay"]),
            area_percent=area_percent,
            area_m2=area_m2,
            # Recomputed because area_m2 here comes from the backend FOV, not from the segmenter.
            severity=self.severity(area_percent, area_m2),
        )
