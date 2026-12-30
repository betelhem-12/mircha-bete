"""Enrich supplied public adverts with their own preview image and description."""
import hashlib, json, re, time, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import urlsplit, urljoin
from io import BytesIO
import requests
from bs4 import BeautifulSoup
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
PHOTOS = ROOT.parent / "frontend" / "public" / "listing-photos"
OUT = DATA / "listing_enrichment.json"
PHOTOS.mkdir(parents=True, exist_ok=True)
existing = json.loads(OUT.read_text(encoding="utf8")) if OUT.exists() else {}
rows = json.loads((DATA / "adverts.json").read_text(encoding="utf8"))
rows += json.loads((DATA / "additional_listings.json").read_text(encoding="utf8"))
rows += json.loads((DATA / "new_listings.json").read_text(encoding="utf8"))
urls = list(dict.fromkeys(r.get("source_url") or r.get("advert_link") for r in rows))
urls = [u for u in urls if u and u.startswith("https://") and urlsplit(u).hostname and
        not urlsplit(u).hostname.endswith("t.me") and u not in existing]
locks = {}
guard = threading.Lock()
def fetch(url):
    host = urlsplit(url).hostname
    with guard:
        lock = locks.setdefault(host, threading.Lock())
    with lock:
        time.sleep(1.1)
        return requests.get(url, timeout=14, headers={"User-Agent":"MirchaBeteRental/1.0"}, stream=True)

def process(url):
    try:
        with fetch(url) as response:
            if response.status_code != 200: return url, None
            html = response.content[:3000000]
            page = BeautifulSoup(html, "html.parser")
            image = page.find("meta", property="og:image") or page.find("meta", attrs={"name":"twitter:image"})
            desc = page.find("meta", property="og:description") or page.find("meta", attrs={"name":"description"})
            result = {}
            if desc and desc.get("content"):
                result["description"] = re.sub(r"\s+", " ", desc["content"]).strip()[:1500]
            if image and image.get("content"):
                image_url = urljoin(response.url, image["content"])
                if urlsplit(image_url).scheme == "https":
                    with fetch(image_url) as pic:
                        if pic.status_code == 200 and pic.headers.get("content-type","").startswith("image/"):
                            raw = pic.raw.read(8_000_001)
                            if len(raw) <= 8_000_000:
                                im = Image.open(BytesIO(raw))
                                if im.width >= 200 and im.height >= 140:
                                    digest = hashlib.sha256(raw).hexdigest()
                                    name = digest + ".jpg"
                                    im.convert("RGB").save(PHOTOS / name, "JPEG", quality=88)
                                    result.update(photo_url="/listing-photos/" + name, photo_hash=digest)
            return url, result or None
    except Exception:
        return url, None

by_host = defaultdict(deque)
for url in urls:
    by_host[urlsplit(url).hostname].append(url)
urls = []
while any(by_host.values()):
    for queue in by_host.values():
        if queue: urls.append(queue.popleft())
with ThreadPoolExecutor(max_workers=16) as pool:
    futures = [pool.submit(process,u) for u in urls]
    for i, f in enumerate(as_completed(futures),1):
        url, result = f.result()
        if result:
            existing[url] = result
        if i % 20 == 0 or i == len(futures):
            temp = OUT.with_suffix(".tmp")
            temp.write_text(json.dumps(existing,ensure_ascii=True,indent=2),encoding="utf8")
            temp.replace(OUT)
            print(f"{i}/{len(futures)} checked, {sum(bool(v.get('photo_url')) for v in existing.values())} photos",flush=True)

from .prepare_enrichment import prepare
prepare()
