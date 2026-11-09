
from pathlib import Path
import random
import shutil

project_dir = Path(__file__).resolve().parent
source_dir = project_dir / "D-Fire"
output_dir = project_dir / "prepared_dataset"

random.seed(42)

for split in ["train", "val", "test"]:
    (output_dir / split / "images").mkdir(parents=True, exist_ok=True)
    (output_dir / split / "labels").mkdir(parents=True, exist_ok=True)

def copy_data(images, source_split, target_split):
    for image_path in images:
        label_path = (
            source_dir / source_split / "labels" / f"{image_path.stem}.txt"
        )

        shutil.copy2(
            image_path,
            output_dir / target_split / "images" / image_path.name
        )

        target_label = (
            output_dir / target_split / "labels" / f"{image_path.stem}.txt"
        )

        if label_path.exists():
            shutil.copy2(label_path, target_label)
        else:
            target_label.write_text("", encoding="utf-8")

train_images = sorted(
    p for p in (source_dir / "train" / "images").iterdir()
    if p.suffix.lower() in [".jpg", ".jpeg", ".png"]
)

test_images = sorted(
    p for p in (source_dir / "test" / "images").iterdir()
    if p.suffix.lower() in [".jpg", ".jpeg", ".png"]
)

random.shuffle(train_images)

val_count = int(len(train_images) * 0.15)

val_images = train_images[:val_count]
training_images = train_images[val_count:]

copy_data(training_images, "train", "train")
copy_data(val_images, "train", "val")
copy_data(test_images, "test", "test")

print("Dataset preparation complete!")
print("Training images:", len(training_images))
print("Validation images:", len(val_images))
print("Testing images:", len(test_images))
print("Prepared dataset:", output_dir)
