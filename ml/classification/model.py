from dataclasses import dataclass
from pathlib import Path

import numpy as np
import timm
import torch
from torch import nn
from torch.utils.data import DataLoader

ARCH = "efficientnet_b0"


@dataclass
class LoadedModel:
    model: nn.Module
    img_size: int
    classes: list[str]


def pick_device() -> torch.device:
    if torch.cuda.is_available():
        return torch.device("cuda")
    if hasattr(torch, "xpu") and torch.xpu.is_available():
        return torch.device("xpu")
    return torch.device("cpu")


def use_amp(device: torch.device) -> bool:
    return device.type == "cuda"


def build_model(num_classes: int, pretrained: bool, drop_rate: float = 0.3) -> nn.Module:
    return timm.create_model(ARCH, pretrained=pretrained, num_classes=num_classes, drop_rate=drop_rate)


def save_best(path: Path, model: nn.Module, classes: list[str], img_size: int) -> None:
    torch.save(
        {"state_dict": model.state_dict(), "classes": classes, "arch": ARCH, "img_size": img_size},
        path,
    )


def load_best(path: Path, device: torch.device) -> LoadedModel:
    ck = torch.load(path, map_location=device, weights_only=True)
    model = timm.create_model(ck["arch"], pretrained=False, num_classes=len(ck["classes"]))
    model.load_state_dict(ck["state_dict"])
    return LoadedModel(model=model.to(device).eval(), img_size=ck["img_size"], classes=ck["classes"])


@torch.no_grad()
def predict_probs(
    model: nn.Module,
    loader: DataLoader[tuple[torch.Tensor, int]],
    device: torch.device,
    tta: bool,
) -> tuple[np.ndarray, np.ndarray]:
    model.eval()
    probs: list[torch.Tensor] = []
    labels: list[torch.Tensor] = []
    for x, y in loader:
        x = x.to(device)
        with torch.autocast(device.type, dtype=torch.float16, enabled=use_amp(device)):
            p = model(x).float().softmax(1)
            if tta:
                p = (p + model(torch.flip(x, dims=[3])).float().softmax(1)) / 2
        probs.append(p.cpu())
        labels.append(y)
    return torch.cat(probs).numpy(), torch.cat(labels).numpy()
