"""Download a small official category from Amazon Reviews 2023.

The files remain under data/raw and are excluded from Git. This script uses only
the Python standard library and records source URLs explicitly.
"""

from pathlib import Path
from urllib.request import urlretrieve

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
BASE = "https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/resolve/main/raw"
FILES = {
    "subscription_boxes_reviews.jsonl": f"{BASE}/review_categories/Subscription_Boxes.jsonl?download=true",
    "subscription_boxes_meta.jsonl": f"{BASE}/meta_categories/meta_Subscription_Boxes.jsonl?download=true",
}


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for name, url in FILES.items():
        destination = RAW / name
        if destination.exists():
            print(f"Exists: {destination}")
            continue
        print(f"Downloading {name}...")
        urlretrieve(url, destination)
        print(f"Saved {destination} ({destination.stat().st_size / 1_000_000:.1f} MB)")


if __name__ == "__main__":
    main()

