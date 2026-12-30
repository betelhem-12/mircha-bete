from datetime import date, datetime, time, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import Response
from urllib.error import URLError
from .map_tiles import get_tile
from .public_listings import public_listing
from pydantic import BaseModel, Field
from sqlalchemy import text

from .database import engine
from .rental_assistant import answer as assistant_answer


app = FastAPI(title="Mircha Bete", version="2.1.0")


@app.get("/api/v1/map-tiles/{z}/{x}/{y}.png")
def map_tile(z: int, x: int, y: int):
    try:
        return Response(get_tile(z, x, y), media_type="image/png",
                        headers={"Cache-Control": "public, max-age=604800"})
    except (ValueError, OSError, URLError):
        raise HTTPException(status_code=503, detail="Map tile unavailable")
_origins = [value.strip() for value in __import__("os").getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,https://mircha-bete-cassiopia.onrender.com,https://mircha-frontend.onrender.com",
).split(",") if value.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)

Currency = Literal["ETB", "USD"]
PropertyType = Literal["house", "apartment", "condominium"]
MIN_COUNT = 5


def run(sql, params=None):
    with engine.connect() as conn:
        return [dict(row) for row in conn.execute(text(sql), params or {}).mappings()]


def resolve_area(value):
    if not value or not value.strip():
        return None
    rows = run("""
        SELECT a.name FROM area_aliases x
        JOIN areas a ON a.name=x.area
        WHERE lower(x.alias)=lower(:value)
        ORDER BY (x.alias=a.name) DESC, a.name
        LIMIT 1
    """, {"value": value.strip()})
    return rows[0]["name"] if rows else None


def source_refs(property_ids):
    if not property_ids:
        return {}
    rows = run("""
        WITH members AS (
          SELECT c.id, COALESCE(d.canonical_id,c.id) AS property_id,
                 c.source_code, c.source_url, c.price_amount, c.currency,
                 c.posted_at, c.captured_at
          FROM current_listings c
          LEFT JOIN duplicate_decisions d
            ON d.candidate_id=c.id AND d.decision='duplicate'
          WHERE c.review_status <> 'excluded'
        ), mentions AS (
          SELECT listing_id, count(*) AS mention_count
          FROM listing_import_occurrences
          WHERE listing_id IS NOT NULL
            AND mention_status IN ('imported','duplicate_url')
          GROUP BY listing_id
        )
        SELECT m.property_id, m.source_url, s.name AS source,
               m.price_amount, m.currency, m.posted_at, m.captured_at,
               l.photo_url, l.description, l.availability,
               COALESCE(n.mention_count,1) AS mention_count
        FROM members m JOIN sources s ON s.code=m.source_code
        JOIN listings l ON l.id=m.id
        LEFT JOIN mentions n ON n.listing_id=m.id
        WHERE m.property_id = ANY(CAST(:ids AS uuid[]))
        ORDER BY s.name, m.source_url
    """, {"ids": [str(value) for value in property_ids]})
    result = {}
    for row in rows:
        result.setdefault(str(row.pop("property_id")), []).append(row)
    return result


def summary(area, bedrooms, currency, property_type=None, start=None, end=None):
    params = {
        "area": area, "beds": bedrooms, "currency": currency,
        "typ": property_type, "start": start, "end": end,
    }
    where = """
        area = :area AND bedrooms = :beds AND currency = :currency
        AND (CAST(:typ AS text) IS NULL OR property_type = CAST(:typ AS text))
        AND (CAST(:start AS timestamptz) IS NULL OR COALESCE(posted_at,captured_at) >= CAST(:start AS timestamptz))
        AND (CAST(:end AS timestamptz) IS NULL OR COALESCE(posted_at,captured_at) < CAST(:end AS timestamptz))
    """
    result = run("""
        SELECT count(*) AS count,
               avg(price_amount) AS average,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY price_amount) AS median,
               percentile_cont(0.25) WITHIN GROUP (ORDER BY price_amount) AS p25,
               percentile_cont(0.75) WITHIN GROUP (ORDER BY price_amount) AS p75,
               min(COALESCE(posted_at,captured_at)) AS first_date,
               max(COALESCE(posted_at,captured_at)) AS last_date,
               max(captured_at) AS latest_capture
        FROM comparable_listings WHERE
    """ + where, params)[0]
    basis = {
        "area": area, "bedrooms": bedrooms, "currency": currency,
        "property_type": property_type, "start": start, "end": end,
        "date_basis": "posted_at_when_known_else_captured_at",
    }
    if result["count"] < MIN_COUNT:
        return {"status": "not_enough_data", "count": result["count"],
                "minimum": MIN_COUNT, "filters": basis, "median": None,
                "average": None, "p25": None, "p75": None, "examples": []}

    examples = run("""
        SELECT id, source_code, source_url, price_amount, currency,
               posted_at, captured_at, area, property_type, bedrooms
        FROM comparable_listings WHERE
    """ + where + """ ORDER BY
        (SELECT l.photo_url FROM listings l WHERE l.id=comparable_listings.id) IS NULL,
        captured_at DESC NULLS LAST, id LIMIT 20""", params)
    refs = source_refs([row["id"] for row in examples])
    for row in examples:
        row["adverts"] = refs.get(str(row["id"]), [])
        if row["adverts"]:
            row["photo_url"] = next((a["photo_url"] for a in row["adverts"] if a.get("photo_url")), None)
            row["description"] = next((a["description"] for a in row["adverts"] if a.get("description")), None)
            row["availability"] = row["adverts"][0].get("availability")
    return public_listing({"status": "ok", **result, "filters": basis, "examples": examples})


@app.get("/health")
def health():
    run("SELECT 1")
    return {"status": "ok"}


@app.get("/api/v1/benchmarks")
def benchmark(
    area: str,
    property_type: PropertyType,
    bedrooms: int = Query(ge=0, le=30),
    currency: Currency = "ETB",
    asking_price: float | None = Query(None, gt=0),
):
    canonical = resolve_area(area)
    if not canonical:
        return {"status": "unsupported_area", "count": 0, "filters": {"area": area}}
    result = summary(canonical, bedrooms, currency, property_type)
    if result["status"] == "ok" and asking_price is not None:
        result["classification"] = (
            "below" if asking_price < result["p25"] else
            "above" if asking_price > result["p75"] else "within"
        )
    return result


@app.get("/api/v1/areas")
def areas(
    property_type: PropertyType,
    bedrooms: int = Query(ge=0, le=30),
    currency: Currency = "ETB",
):
    names = run("""
        SELECT DISTINCT area FROM comparable_listings
        WHERE bedrooms=:beds AND currency=:currency AND property_type=:typ
        ORDER BY area
    """, {"beds": bedrooms, "currency": currency, "typ": property_type})
    return {"areas": [summary(row["area"], bedrooms, currency, property_type) for row in names]}


@app.get("/api/v1/trends")
def trends(
    area: str,
    property_type: PropertyType,
    bedrooms: int = Query(ge=0, le=30),
    start: date | None = None,
    split: date | None = None,
    end: date | None = None,
    currency: Currency = "ETB",
):
    if not start or not split or not end or not start < split < end:
        raise HTTPException(422, "Provide start < split < end. End is exclusive.")
    canonical = resolve_area(area)
    if not canonical:
        return {"status": "unsupported_area"}
    bounds = [datetime.combine(day, time.min, timezone.utc) for day in (start, split, end)]
    first = summary(canonical, bedrooms, currency, property_type, bounds[0], bounds[1])
    second = summary(canonical, bedrooms, currency, property_type, bounds[1], bounds[2])
    enough = first["status"] == "ok" and second["status"] == "ok"
    return {
        "status": "ok" if enough else "not_enough_data",
        "first": first, "second": second,
        "change_percent": (second["median"] / first["median"] - 1) * 100 if enough else None,
    }


@app.get("/api/v1/listings")
def listings(
    area: str | None = None,
    currency: Currency | None = None,
    limit: int = Query(100, ge=1, le=500),
):
    canonical = resolve_area(area) if area else None
    if area and not canonical:
        return {"listings": []}
    rows = run("""
        SELECT id, source_code, source_url, area, property_type, bedrooms, size_m2,
               price_amount, currency, price_period, posted_at, captured_at
        FROM comparable_listings
        WHERE (CAST(:area AS text) IS NULL OR area=:area)
          AND (CAST(:currency AS text) IS NULL OR currency=:currency)
        ORDER BY captured_at DESC NULLS LAST LIMIT :limit
    """, {"area": canonical, "currency": currency, "limit": limit})
    refs = source_refs([row["id"] for row in rows])
    for row in rows:
        row["adverts"] = refs.get(str(row["id"]), [])
    return public_listing({"listings": rows})


@app.get("/api/v1/sources/status")
def sources():
    return {"sources": run("""
        SELECT s.code, s.name, s.homepage, s.kind,
               max(ds.captured_at) AS last_collected_at,
               count(DISTINCT l.id) AS stored_listings,
               count(DISTINCT o.id) AS source_mentions,
               count(DISTINCT o.id) FILTER (WHERE o.mention_status='missing_source_url') AS missing_source_links
        FROM sources s
        LEFT JOIN dataset_snapshots ds ON ds.source_code=s.code
        LEFT JOIN listings l ON l.source_code=s.code
        LEFT JOIN listing_import_occurrences o ON o.source_code=s.code
        GROUP BY s.code,s.name,s.homepage,s.kind
        ORDER BY s.name
    """)}


@app.get("/api/v1/homes")
def homes(
    area: str | None = None,
    max_price: float | None = Query(None, gt=0),
    property_type: PropertyType | None = None,
    bedrooms: int | None = Query(None, ge=0, le=30),
):
    canonical = resolve_area(area) if area else None
    if area and not canonical:
        return {"listings": []}
    rows = run("""
        SELECT c.id, c.source_code, s.name AS source, c.source_url, c.area,
               l.sub_city, c.property_type, c.bedrooms, l.size_m2, l.bathrooms,
               l.floor, l.photo_url, l.description, l.latitude, l.longitude,
               l.availability, c.price_amount, c.currency,
               c.price_period, c.posted_at, c.captured_at, c.review_status,
               c.confidence, c.verification_method
        FROM current_listings c
        JOIN listings l ON l.id=c.id
        JOIN sources s ON s.code=c.source_code
        WHERE c.currency='ETB' AND c.price_period='monthly' AND c.source_url IS NOT NULL
          AND c.review_status <> 'excluded'
          AND NOT EXISTS (SELECT 1 FROM duplicate_decisions d
              WHERE d.candidate_id=c.id AND d.decision='duplicate')
          AND (CAST(:area AS text) IS NULL OR lower(c.area)=lower(:area) OR lower(l.sub_city)=lower(:area))
          AND (CAST(:max AS numeric) IS NULL OR c.price_amount<=CAST(:max AS numeric))
          AND (CAST(:type AS text) IS NULL OR c.property_type=CAST(:type AS text))
          AND (CAST(:beds AS integer) IS NULL OR c.bedrooms=CAST(:beds AS integer))
        ORDER BY c.captured_at DESC NULLS LAST,c.id
        LIMIT 500
    """, {"area": canonical, "max": max_price, "type": property_type, "beds": bedrooms})
    refs = source_refs([row["id"] for row in rows])
    result = []
    for row in rows:
        adverts = refs.get(str(row["id"]), [])
        count = sum(int(ref.get("mention_count") or 1) for ref in adverts) or 1
        row["property_id"] = str(row["id"])
        row["adverts"] = adverts or [{
            "source": row["source"], "source_url": row["source_url"],
            "price_amount": row["price_amount"], "currency": row["currency"],
            "mention_count": 1,
        }]
        row["advert_count"] = count
        row["source_count"] = len({a["source"] for a in adverts})
        row["match_reason"] = "grouped adverts" if count > 1 else "single source advert"
        if not row.get("photo_url"):
            row["photo_url"] = next((a["photo_url"] for a in adverts if a.get("photo_url")), None)
        result.append(row)
    return public_listing({"listings": result})

class AssistantQuestion(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


@app.post("/api/v1/assistant")
def rental_assistant(question: AssistantQuestion):
    if not question.message.strip():
        raise HTTPException(400, "Enter a question.")
    try:
        listings = homes(area=None, max_price=None, property_type=None, bedrooms=None)["listings"]
        return assistant_answer(question.message, listings)
    except ValueError:
        raise HTTPException(400, "Enter a valid question.")
    except Exception:
        raise HTTPException(503, "The rental assistant is unavailable. Check the Gemini configuration or try again later.")


_photos = Path(__file__).resolve().parents[1] / "photos"
_photos.mkdir(exist_ok=True)
app.mount("/photos", StaticFiles(directory=_photos), name="photos")
