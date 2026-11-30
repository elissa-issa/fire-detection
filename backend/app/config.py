from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    use_fake_yolo: bool = True
    use_fake_cnn: bool = True
    use_fake_unet: bool = True

    yolo_weights_path: Path = Path("weights/yolo26m_640.pt")
    cnn_weights_path: Path = Path("weights/cnn_best.pth")
    unet_weights_path: Path = Path("weights/unet_best.pth")

    cnn_tta: bool = False

    camera_hfov_deg: float = Field(default=84.0, gt=0, lt=180)
    camera_vfov_deg: float = Field(default=62.0, gt=0, lt=180)

    max_upload_mb: float = Field(default=10.0, gt=0)
    monitor_capacity: int = Field(default=50, gt=0)
    cors_origins: list[str] = ["*"]

    @field_validator("yolo_weights_path", "cnn_weights_path", "unet_weights_path")
    @classmethod
    def resolve_relative_to_backend(cls, value: Path) -> Path:
        return value if value.is_absolute() else BACKEND_DIR / value

    @property
    def max_upload_bytes(self) -> int:
        return int(self.max_upload_mb * 1024 * 1024)


@lru_cache
def get_settings() -> Settings:
    return Settings()
