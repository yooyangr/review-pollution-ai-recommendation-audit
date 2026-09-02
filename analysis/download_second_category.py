"""Download the official Amazon Reviews 2023 Gift Cards category."""

from pathlib import Path
from urllib.request import urlretrieve

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
BASE = "https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/resolve/main/raw"
FILES = {
    "gift_cards_reviews.jsonl": f"{BASE}/review_categories/Gift_Cards.jsonl?download=true",
    "gift_cards_meta.jsonl": f"{BASE}/meta_categories/meta_Gift_Cards.jsonl?download=true",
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
