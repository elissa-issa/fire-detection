import argparse
from pathlib import Path

from PIL import Image

JUNK_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}


def find_junk(root: Path) -> list[Path]:
    return [
        p for p in root.rglob("*")
        if p.is_file() and (p.name.startswith("._") or p.name in JUNK_NAMES)
    ]


def find_broken_images(root: Path) -> list[Path]:
    broken = []
    for p in root.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in IMAGE_EXTS or p.name.startswith("._"):
            continue
        try:
            with Image.open(p) as img:
                img.verify()
        except Exception:
            broken.append(p)
    return broken


def format_size(num_bytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if num_bytes < 1024:
            return f"{num_bytes:.1f} {unit}"
        num_bytes /= 1024
    return f"{num_bytes:.1f} TB"


def main() -> None:
    parser = argparse.ArgumentParser(description="Remove macOS metadata files and detect broken images in a dataset.")
    parser.add_argument("root", type=Path, help="Path to the dataset folder")
    parser.add_argument("--delete", action="store_true", help="Actually delete junk files (default is a dry run)")
    parser.add_argument("--verify", action="store_true", help="Also check every real image can be opened")
    args = parser.parse_args()

    root = args.root.resolve()
    if not root.is_dir():
        raise SystemExit(f"Folder not found: {root}")

    junk = find_junk(root)
    total = sum(p.stat().st_size for p in junk)
    print(f"Found {len(junk)} junk files ({format_size(total)}) in {root}")

    by_ext: dict[str, int] = {}
    for p in junk:
        ext = p.suffix.lower() or "(none)"
        by_ext[ext] = by_ext.get(ext, 0) + 1
    for ext, count in sorted(by_ext.items(), key=lambda kv: -kv[1]):
        print(f"  {ext}: {count}")

    if args.delete:
        failed = 0
        for p in junk:
            try:
                p.unlink()
            except OSError as e:
                failed += 1
                print(f"Could not delete {p}: {e}")
        print(f"Deleted {len(junk) - failed} files.")
    else:
        for p in junk[:10]:
            print(f"  e.g. {p.relative_to(root)}")
        print("Dry run only. Re-run with --delete to remove them.")

    if args.verify:
        print("Verifying images...")
        broken = find_broken_images(root)
        print(f"Found {len(broken)} unreadable images.")
        if broken:
            report = root / "broken_images.txt"
            report.write_text("\n".join(str(p.relative_to(root)) for p in broken), encoding="utf-8")
            print(f"List saved to {report}")


if __name__ == "__main__":
    main()
