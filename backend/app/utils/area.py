import math


def ground_footprint_m2(height_m: float, hfov_deg: float, vfov_deg: float) -> float:
    width_m = 2.0 * height_m * math.tan(math.radians(hfov_deg) / 2.0)
    depth_m = 2.0 * height_m * math.tan(math.radians(vfov_deg) / 2.0)
    return width_m * depth_m


def area_m2_from_percent(area_percent: float, height_m: float | None, hfov_deg: float, vfov_deg: float) -> float | None:
    if height_m is None:
        return None
    return area_percent / 100.0 * ground_footprint_m2(height_m, hfov_deg, vfov_deg)
