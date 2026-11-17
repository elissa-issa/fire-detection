from collections.abc import Sequence

from PIL import Image, ImageDraw, ImageFont

from app import strings
from app.models.types import BoxLabel, Detection

BOX_COLORS: dict[BoxLabel, tuple[int, int, int]] = {
    "fire": (255, 69, 0),
    "smoke": (160, 160, 170),
}
TEXT_COLOR: tuple[int, int, int] = (255, 255, 255)


def draw_detections(image: Image.Image, detections: Sequence[Detection]) -> Image.Image:
    annotated = image.convert("RGB")
    if not detections:
        return annotated
    draw = ImageDraw.Draw(annotated)
    line_width = max(2, round(min(annotated.size) / 200))
    font = ImageFont.load_default(size=max(12, round(min(annotated.size) / 30)))
    for detection in detections:
        color = BOX_COLORS[detection.label]
        draw.rectangle((detection.x1, detection.y1, detection.x2, detection.y2), outline=color, width=line_width)
        text = strings.BOX_LABEL_TEMPLATE.format(label=detection.label, confidence=detection.confidence)
        left, top, right, bottom = draw.textbbox((detection.x1, detection.y1), text, font=font)
        label_height = bottom - top
        label_top = max(0.0, detection.y1 - label_height - 4)
        draw.rectangle((detection.x1, label_top, detection.x1 + (right - left) + 6, label_top + label_height + 4), fill=color)
        draw.text((detection.x1 + 3, label_top + 2 - (top - detection.y1)), text, fill=TEXT_COLOR, font=font)
    return annotated
