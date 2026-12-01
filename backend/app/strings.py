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

YOLO_INCOMPATIBLE_TASK: Final = "YOLO checkpoint {path} must be a detection model, got task {task!r}."
YOLO_INCOMPATIBLE_CLASSES: Final = "YOLO checkpoint {path} must map 0 to smoke and 1 to fire, got {names!r}."

CNN_UNKNOWN_CLASS: Final = "Checkpoint class '{name}' is not one of the supported CNN classes."

LOG_WEIGHTS_MISSING: Final = "Weights for %s not found at %s. Falling back to the fake model."
LOG_LOAD_FAILED: Final = "Loading the real %s model failed (%s). Falling back to the fake model."
LOG_MODEL_LOADED: Final = "%s model ready (%s)."

BOX_LABEL_TEMPLATE: Final = "{label} {confidence:.0%}"

ERROR_CAMERA_NOT_FOUND: Final = "Camera '{camera_id}' does not exist."
ERROR_ALERT_NOT_FOUND: Final = "Alert {alert_id} does not exist."
ERROR_DUPLICATE_CAMERA: Final = "Camera id '{camera_id}' is listed more than once in {path}."

LOG_CAMERAS_MISSING: Final = "Camera list %s not found. Monitoring has no cameras."
LOG_CAMERA_SOURCE_MISSING: Final = "Video for camera %s not found at %s."
LOG_CAMERA_UNAVAILABLE: Final = "Camera %s could not be opened. Retrying in %.0f s."
LOG_CAMERA_ANALYSIS_FAILED: Final = "Analysis of camera %s failed: %s"
LOG_CAMERA_ALERT: Final = "Alert #%d: %s on camera %s."
