import argparse
import time
from pathlib import Path

import httpx

IMAGE_TYPES: dict[str, str] = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Simulate a CCTV/drone feed: send every image in a folder to the FireScope monitor, "
        "then keep sending images that are added to the folder"
    )
    p.add_argument("folder", type=Path)
    p.add_argument("--url", default="http://127.0.0.1:8000")
    p.add_argument("--source", default="camera-1")
    p.add_argument("--interval", type=float, default=3.0)
    p.add_argument("--drone-height", type=float)
    p.add_argument("--once", action="store_true", help="stop after the images already in the folder")
    return p.parse_args()


def pending_images(folder: Path, sent: set[Path]) -> list[Path]:
    return sorted(p for p in folder.iterdir() if p.suffix.lower() in IMAGE_TYPES and p not in sent)


def send_frame(client: httpx.Client, args: argparse.Namespace, path: Path) -> None:
    data = {"source": args.source}
    if args.drone_height is not None:
        data["drone_height_m"] = str(args.drone_height)
    files = {"file": (path.name, path.read_bytes(), IMAGE_TYPES[path.suffix.lower()])}
    response = client.post(f"{args.url.rstrip('/')}/monitor/frames", files=files, data=data)
    if response.status_code != 200:
        print(f"{path.name}: HTTP {response.status_code} {response.text}")
        return
    event = response.json()
    analysis = event["analysis"]
    label = "ALERT" if event["alert"] else "ok"
    print(f"#{event['id']:<4} {label:<6} {path.name:<40} {analysis['verdict']:<22} {analysis['timings_ms']['total_ms']:.0f} ms")


def main() -> None:
    args = parse_args()
    if not args.folder.is_dir():
        raise SystemExit(f"Folder not found: {args.folder}")
    sent: set[Path] = set()
    with httpx.Client(timeout=120) as client:
        while True:
            batch = pending_images(args.folder, sent)
            if not batch and args.once:
                break
            for path in batch:
                send_frame(client, args, path)
                sent.add(path)
                time.sleep(args.interval)
            if not batch:
                time.sleep(args.interval)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
