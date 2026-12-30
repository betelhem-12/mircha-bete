"""On-demand OpenStreetMap tiles for the interactive property map."""
from pathlib import Path
from urllib.request import Request, urlopen
import time
from urllib.error import URLError
from io import BytesIO
from PIL import Image

_cache = Path(__file__).resolve().parents[1] / "map-cache"
_lifetime = 7 * 24 * 60 * 60


def get_tile(z: int, x: int, y: int, allow_parent: bool = True) -> bytes:
    if not (0 <= z <= 19 and 0 <= x < 2**z and 0 <= y < 2**z):
        raise ValueError("Invalid tile")
    file = _cache / str(z) / str(x) / f"{y}.png"
    if file.exists() and time.time() - file.stat().st_mtime < _lifetime:
        return file.read_bytes()
    request = Request(
        f"https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        headers={"User-Agent": "MirchaBeteRentalMap/1.0"},
    )
    for attempt in range(2):
        try:
            with urlopen(request, timeout=6) as response:
                data = response.read()
            break
        except (OSError, URLError):
            if attempt == 1:
                if z <= 1 or not allow_parent:
                    raise
                parent = get_tile(z - 1, x // 2, y // 2, False)
                image = Image.open(BytesIO(parent))
                width, height = image.size
                left, top = (x % 2) * width // 2, (y % 2) * height // 2
                image = image.crop((left, top, left + width // 2, top + height // 2))
                image = image.resize((width, height), Image.Resampling.BILINEAR)
                output = BytesIO()
                image.save(output, format="PNG")
                return output.getvalue()
            time.sleep(0.5 * (attempt + 1))
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(data)
    return data
