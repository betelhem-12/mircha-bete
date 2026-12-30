"""Remove known source logos and calculate image fingerprints for matching."""
import json
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PHOTOS = ROOT.parent / "frontend" / "public" / "listing-photos"
DATA = ROOT / "data" / "listing_enrichment.json"
LOGOS = {
    "19f2d63d16fec5d0f3273d1924fa1936f4b1d046b9101ecfacee2f8e6b8faa8a",
    "16f6093eb2e0f28d4f10572fb447a6067d3d08a739c732c83bb832dfd96ef646",
}

def prepare():
    if not DATA.exists():
        return
    data = json.loads(DATA.read_text(encoding="utf8"))
    for item in data.values():
        if item.get("photo_hash") in LOGOS:
            for field in ("photo_url", "photo_hash", "visual_hash"):
                item.pop(field, None)
            continue
        name = item.get("photo_url", "").rsplit("/", 1)[-1]
        if not name or not (PHOTOS / name).is_file():
            continue
        with Image.open(PHOTOS / name) as image:
            pixels = list(image.convert("L").resize((9,8), Image.Resampling.LANCZOS).getdata())
        bits = 0
        for y in range(8):
            for x in range(8):
                bits = (bits << 1) | (pixels[y*9+x] > pixels[y*9+x+1])
        item["visual_hash"] = f"{bits:016x}"
    DATA.write_text(json.dumps(data, indent=2, ensure_ascii=True), encoding="utf8")
    print("Prepared listing photos.")

if __name__ == "__main__":
    prepare()
