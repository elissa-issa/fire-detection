# Fire segmentation (U-Net)

Semantic segmentation of fire: every pixel is classified as **fire** or **background**.
Model: U-Net with a ResNet34 encoder pretrained on ImageNet (`segmentation-models-pytorch`).

## Data (not in the repo - too large)
- **FLAME** (IEEE DataPort): 2,003 drone frames (3840x2160) + fire masks
- **BoWFire**: 226 ground-level photos (119 fire, 107 non-fire) + masks

Keep the raw datasets and the prepared data **outside** the repo.

## Scripts
| Script | What it does |
|---|---|
| `prep_segmentation.py` | Pairs images/masks, halves FLAME frames and cuts them into 512x512 tiles, fits BoWFire into 512x512, splits train/val/test 80/10/10 (FLAME split in blocks of consecutive frames to avoid leakage) |
| `train_unet.py` | Trains the U-Net (Dice + BCE loss, augmentation, BoWFire oversampled to ~20% of each epoch, mixed precision). Saves `models/unet_best.pth` (best val score) |
| `evaluate_unet.py` | Test-set metrics (IoU, Dice/F1, precision, recall), confusion matrix, training curves, example images |

## Usage (from this folder)
```
python prep_segmentation.py --flame-images <FLAME images> --flame-masks <FLAME masks> \
    --bowfire-img <BoWFire img> --bowfire-gt <BoWFire gt> --out <data dir>/seg
python train_unet.py --data <data dir>/seg --epochs 30
python evaluate_unet.py --data <data dir>/seg --model models/unet_best.pth
```

## Trained model
`unet_best.pth` (~100 MB) is not in Git (`*.pth` is ignored). Download it from the team Drive and put it in
`backend/weights/unet_best.pth`.

## Test results (epoch 17 model, 2,423 unseen images)
| Metric | FLAME | BoWFire | All |
|---|---|---|---|
| IoU | 0.722 | 0.799 | 0.729 |
| Dice (F1) | 0.839 | 0.889 | 0.843 |
| Precision | 0.902 | 0.880 | 0.900 |
| Recall | 0.784 | 0.898 | 0.794 |
