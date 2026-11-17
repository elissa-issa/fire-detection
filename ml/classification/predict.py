import argparse
from pathlib import Path

import torch
from PIL import Image

from classification.data import eval_transform
from classification.model import load_best, pick_device


class FireClassifier:
    def __init__(self, weights: Path, tta: bool = True, device: torch.device | None = None) -> None:
        self.device = device or pick_device()
        loaded = load_best(weights, self.device)
        self.model = loaded.model
        self.classes = loaded.classes
        self.transform = eval_transform(loaded.img_size)
        self.tta = tta

    @torch.no_grad()
    def predict(self, image: Image.Image | Path | str) -> tuple[str, float]:
        if not isinstance(image, Image.Image):
            image = Image.open(image)
        x = self.transform(image.convert("RGB")).unsqueeze(0).to(self.device)
        probs = self.model(x).softmax(1)
        if self.tta:
            probs = (probs + self.model(torch.flip(x, dims=[3])).softmax(1)) / 2
        i = int(probs[0].argmax())
        return self.classes[i], float(probs[0, i])


def main() -> None:
    p = argparse.ArgumentParser(description="Classify images as neither / smoke / fire / fire_smoke")
    p.add_argument("images", type=Path, nargs="+")
    p.add_argument("--weights", type=Path, default=Path("runs/cnn_320/cnn_best.pth"))
    p.add_argument("--no-tta", action="store_true")
    args = p.parse_args()

    clf = FireClassifier(args.weights, tta=not args.no_tta)
    for path in args.images:
        label, conf = clf.predict(path)
        print(f"{path.name}: {label} ({conf:.1%})")


if __name__ == "__main__":
    main()
