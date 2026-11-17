import base64
import io

from PIL import Image, UnidentifiedImageError

ALLOWED_CONTENT_TYPES: frozenset[str] = frozenset({"image/jpeg", "image/jpg", "image/png"})
ALLOWED_FORMATS: frozenset[str] = frozenset({"JPEG", "PNG"})


class InvalidImageError(ValueError):
    pass


def decode_image(data: bytes) -> Image.Image:
    try:
        with Image.open(io.BytesIO(data)) as raw:
            if raw.format not in ALLOWED_FORMATS:
                raise InvalidImageError(raw.format)
            return raw.convert("RGB")
    except (UnidentifiedImageError, OSError) as error:
        raise InvalidImageError(str(error)) from error


def encode_png_base64(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")
