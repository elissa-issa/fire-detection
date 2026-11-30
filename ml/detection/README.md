# FireScope ML

Training and evaluation scripts for the D-Fire models.

```
ml/
  dfire.py                 shared D-Fire labels and train/val/test split
  classification/
    data.py                dataset, transforms, loaders
    model.py               EfficientNet build/save/load, prediction helper
    train.py               train the classifier (resumable)
    evaluate.py            compare runs on val (with/without TTA), test the winner
    predict.py             FireClassifier + command-line prediction
  detection/
    train.py               train + evaluate the YOLO detector
```

All models use the same split: D-Fire's official `train`/`test`, with 15% of `train` held out as validation (stratified, `random_state=42`).

Classes: `neither`, `smoke`, `fire`, `fire_smoke` (YOLO labels: 0 = smoke, 1 = fire).

## Setup (Windows, PowerShell)

```powershell
cd ml
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/xpu
python -m pip install -r requirements.txt
```

The second line installs the Intel GPU (XPU) build of PyTorch. On an NVIDIA machine use the CUDA build instead. The scripts pick CUDA, then Intel XPU, then CPU automatically.

Run every command from inside `ml/`. `--data-root` is the folder that contains D-Fire's `train/` and `test/` folders.

## Classification

```powershell
python -m classification.train --data-root "C:\path\to\D-Fire" --out runs/cnn_320 --img-size 320
python -m classification.train --data-root "C:\path\to\D-Fire" --out runs/cnn_224 --img-size 224 --batch 64
python -m classification.evaluate --data-root "C:\path\to\D-Fire" --runs runs/cnn_224 runs/cnn_320
python -m classification.predict image1.jpg image2.jpg --weights runs/cnn_320/cnn_best.pth
```

- Training saves `cnn_best.pth` (best val macro F1), `last.pth` and `history.csv` to `--out`.
- Running the same command again resumes from `last.pth`. Use `--fresh` to start over.
- `evaluate` compares every run with and without flip TTA on validation, then evaluates only the winner on the test set and saves `test_report.txt`, `confusion_matrix.png` and `training_curves.png` in the winner's folder.
- Checkpoints are compatible with the ones trained in Colab (`MyDrive/fire_cnn`, `MyDrive/fire_cnn_320`): copy those folders into `runs/` to evaluate them here.

Final model: EfficientNet-B0, 320px, flip TTA. Test accuracy 0.947, macro F1 0.909.

## Detection

```powershell
python -m detection.train --data-root "C:\path\to\D-Fire"
python -m detection.train --data-root "C:\path\to\D-Fire" --resume
python -m detection.train --data-root "C:\path\to\D-Fire" --eval-only
python -m detection.threshold --data-root "C:\path\to\D-Fire" --split val
python -m detection.threshold --data-root "C:\path\to\D-Fire" --split test
```

- Defaults reproduce the final model: YOLO26m, 640px, batch 8, 50 epochs (early stopping after 15 epochs without improvement), confidence 0.15.
- Results go to `runs/yolo/yolo26m_640/`, including `weights/best.pt` and `test_report.txt` (mAP plus how many fire/smoke test images get no box at all).
- `detection.threshold` prints image-level accuracy, missed hazards and false alarms for confidence 0.05 to 0.40. Choose the threshold on `val`, then report `test`.

Final model: YOLO26m, 640px, confidence 0.15 (chosen on val). Test mAP50 0.801, mAP50-95 0.467 (smoke 0.861, fire 0.740).

Experiments on the same split (test mAP50): YOLO26s 416px 0.768, YOLO26s 640px 0.789, YOLO26s 640px with CLAHE preprocessing 0.790 (no real gain), YOLO26s 640px with test-time augmentation 0.785 (no gain), YOLO26m 640px 0.801. Fine-tuning on a FASDD sample lowered image-level accuracy on D-Fire to 86.4% and was dropped.

## Colab

Upload the `ml/` folder to Drive, then:

```python
%cd /content/drive/MyDrive/ml
!pip -q install timm ultralytics
!python -m classification.train --data-root /content/dfire --out /content/drive/MyDrive/fire_cnn_320 --img-size 320
```
