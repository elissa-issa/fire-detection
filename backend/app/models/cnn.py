from pathlib import Path

import numpy as np
import timm
import torch
from PIL import Image

from app import strings
from app.models.types import CNN_LABELS, Classification, CnnLabel

IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

CLASS_ALIASES: dict[str, CnnLabel] = {
    "neither": "neither",
    "neitherfirenorsmoke": "neither",
    "none": "neither",
    "smoke": "smoke",
    "fire": "fire",
    "fire_smoke": "fire_smoke",
    "firesmoke": "fire_smoke",
    "bothfireandsmoke": "fire_smoke",
}


def normalize_class_name(name: str) -> CnnLabel:
    key = name.strip().lower().replace("-", "_").replace(" ", "_")
    label = CLASS_ALIASES.get(key) or CLASS_ALIASES.get(key.replace("_", ""))
    if label is None:
        raise ValueError(strings.CNN_UNKNOWN_CLASS.format(name=name))
    return label


class CnnClassifier:
    is_fake: bool = False

    def __init__(self, weights_path: Path, tta: bool = False) -> None:
        checkpoint: dict[str, object] = torch.load(weights_path, map_location="cpu", weights_only=True)
        class_names = [str(name) for name in checkpoint["classes"]]
        self.classes: list[CnnLabel] = [normalize_class_name(name) for name in class_names]
        self.arch = str(checkpoint["arch"])
        self.img_size = int(checkpoint["img_size"])
        self.tta = tta
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = timm.create_model(self.arch, pretrained=False, num_classes=len(self.classes))
        state_dict: dict[str, torch.Tensor] = checkpoint["state_dict"]
        self.model.load_state_dict({key.removeprefix("module."): value for key, value in state_dict.items()})
        self.model.to(self.device).eval()

    def preprocess(self, image: Image.Image) -> torch.Tensor:
        resized = image.convert("RGB").resize((self.img_size, self.img_size), Image.Resampling.BILINEAR)
        array = (np.asarray(resized, dtype=np.float32) / 255.0 - IMAGENET_MEAN) / IMAGENET_STD
        return torch.from_numpy(array.transpose(2, 0, 1).copy()).unsqueeze(0)

    @torch.inference_mode()
    def predict(self, image: Image.Image) -> Classification:
        batch = self.preprocess(image).to(self.device)
        if self.tta:
            batch = torch.cat([batch, torch.flip(batch, dims=[3])])
        probabilities = torch.softmax(self.model(batch), dim=1).mean(dim=0)
        scores: dict[CnnLabel, float] = {label: 0.0 for label in CNN_LABELS}
        for label, score in zip(self.classes, probabilities.tolist()):
            scores[label] = round(float(score), 4)
        best = max(scores, key=lambda name: scores[name])
        return Classification(label=best, confidence=scores[best], probabilities=scores)
