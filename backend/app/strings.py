from typing import Final

from app.models.types import Verdict

APP_TITLE: Final = "FireScope API"
APP_DESCRIPTION: Final = "Fire and smoke analysis: YOLO detection, CNN classification and U-Net segmentation."

VERDICT_MESSAGES: Final[dict[Verdict, str]] = {
    "no_fire": "No fire or smoke detected.",
    "smoke": "Smoke detected.",
    "fire": "Fire detected.",
    "fire_smoke": "Fire and smoke detected.",
    "possible_false_alarm": "The detector found fire or smoke regions, but the classifier sees neither. This may be a false alarm.",
}

ERROR_UNSUPPORTED_TYPE: Final = "Unsupported file type. Please upload a JPG or PNG image."
ERROR_FILE_TOO_LARGE: Final = "File is too large. The maximum allowed size is {max_mb:g} MB."
ERROR_EMPTY_FILE: Final = "The uploaded file is empty."
ERROR_INVALID_IMAGE: Final = "The uploaded file could not be read as an image."
ERROR_MODEL_NOT_IMPLEMENTED: Final = "A required model is not available yet: {detail}"

YOLO_NOT_IMPLEMENTED: Final = "YoloDetector.predict is not implemented yet. Plug the trained YOLO model in app/models/yolo.py."
UNET_NOT_IMPLEMENTED: Final = "UNetSegmenter.predict is not implemented yet. Plug the trained U-Net model in app/models/unet.py."

CNN_UNKNOWN_CLASS: Final = "Checkpoint class '{name}' is not one of the supported CNN classes."

LOG_WEIGHTS_MISSING: Final = "Weights for %s not found at %s. Falling back to the fake model."
LOG_LOAD_FAILED: Final = "Loading the real %s model failed (%s). Falling back to the fake model."
LOG_MODEL_LOADED: Final = "%s model ready (%s)."

BOX_LABEL_TEMPLATE: Final = "{label} {confidence:.0%}"
