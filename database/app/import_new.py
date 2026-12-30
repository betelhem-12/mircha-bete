"""Import the user supplied, de-identified listings snapshot idempotently."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from datetime import date, datetime, time, timezone
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import text

from .build_seed import uid
from .collect import ROOT
from .database import engine


DATA_PATH = ROOT / "data" / "additional_listings.json"
SOURCE_INFO = {
    "Jiji": ("jiji", "Jiji", "https://jiji.com.et/", "website", {"jiji.com.et"}),
    "Real.et": ("realet", "Real.et", "https://real.et/", "website", {"real.et"}),
    "BetDelala": ("betdelala", "BetDelala", "https://betdelala.com/", "website", {"betdelala.com"}),
    "Live Ethio": ("liveethio", "Live Ethio", "https://livingethio.com/", "website", {"livingethio.com"}),
    "Lembosa": ("lembosa", "Lembosa", "https://lembosa.com/", "website", {"lembosa.com"}),
    "Your Delala Property": ("yourdelala", "Your Delala Property", "https://t.me/YourDelala_Property", "telegram", {"t.me"}),
}
PAYLOAD_FIELDS = (
    "sub_city", "neighbourhood", "property_type", "bedrooms", "size_sqm",
    "monthly_price", "currency", "captured_at", "source", "source_website",
    "advert_link", "photo_available",
)


def clean_text(value):
    return value.strip() if isinstance(value, str) and value.strip() else None


def valid_url(value, hosts):
    if not isinstance(value, str):
        return False
    try:
        parsed = urlsplit(value.strip())
        host = (parsed.hostname or "").lower()
        return parsed.scheme == "https" and host in hosts and bool(parsed.path)
    except ValueError:
        return False


def parse_capture(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (AttributeError, TypeError, ValueError):
        return None


def source_url_from(row):
    return clean_text(row.get("advert_link"))


def load_rows():
    raw = DATA_PATH.read_bytes()
    return hashlib.sha256(raw).hexdigest()[:20], json.loads(raw.decode("utf-8"))


def import_rows():
    dataset_version, rows = load_rows()
    counts = Counter()
    seen_urls = set()

    with engine.begin() as db:
        for source_name, (code, name, homepage, kind, _) in SOURCE_INFO.items():
            db.execute(text("""
                INSERT INTO sources (code, name, homepage, kind)
                VALUES (:code, :name, :homepage, :kind)
                ON CONFLICT (code) DO UPDATE SET name=EXCLUDED.name,
                    homepage=EXCLUDED.homepage, kind=EXCLUDED.kind
            """), {"code": code, "name": name, "homepage": homepage, "kind": kind})

        for row_number, row in enumerate(rows, start=1):
            source_name = clean_text(row.get("source"))
            info = SOURCE_INFO.get(source_name)
            if not info:
                counts["unknown_source"] += 1
                continue
            code, name, homepage, kind, hosts = info
            url = source_url_from(row)
            source_website = clean_text(row.get("source_website"))
            captured = parse_capture(row.get("captured_at"))
            property_type = (clean_text(row.get("property_type")) or "").lower()
            if property_type in {"condo", "condominium"}:
                property_type = "condominium"
            if property_type not in {"house", "apartment", "condominium"}:
                property_type = None
            area = clean_text(row.get("neighbourhood")) or clean_text(row.get("sub_city"))
            sub_city = clean_text(row.get("sub_city"))
            bedrooms = row.get("bedrooms")
            size = row.get("size_sqm")
            amount = row.get("monthly_price")
            currency = clean_text(row.get("currency"))
            payload = {field: row.get(field) for field in PAYLOAD_FIELDS}

            # Keep every input row auditable, including rows without an advert URL.
            existing_occurrence = db.execute(text("""
                SELECT id FROM listing_import_occurrences
                WHERE dataset_version=:version AND row_number=:row
            """), {"version": dataset_version, "row": row_number}).first()
            if existing_occurrence:
                counts["already_imported"] += 1
                continue

            status = "imported"
            listing_id = None
            if not url:
                status = "missing_source_url"
            elif not valid_url(url, hosts):
                status = "invalid_source_url"
            elif captured is None:
                status = "review"

            if status in {"imported", "review"} and url and valid_url(url, hosts):
                existing = db.execute(text("SELECT id FROM listings WHERE source_url=:url"), {"url": url}).first()
                listing_id = str(existing[0]) if existing else uid(url)
                if not existing:
                    if area:
                        db.execute(text("INSERT INTO areas(name) VALUES (:area) ON CONFLICT DO NOTHING"), {"area": area})
                        db.execute(text("INSERT INTO area_aliases(alias,area) VALUES (:area,:area) ON CONFLICT DO NOTHING"), {"area": area})
                    review_status = "eligible" if (
                        captured is not None and area and property_type and bedrooms is not None
                        and isinstance(amount, (int, float)) and amount > 0
                        and currency in {"ETB", "USD"}
                    ) else "review"
                    if area and area.lower() == "real":
                        review_status = "review"
                    db.execute(text("""
                        INSERT INTO listings (id, source_code, source_url, area, original_area,
                            sub_city, property_type, bedrooms, size_m2, confidence,
                            verification_method, review_status, photo_url, description,
                            latitude, longitude, availability)
                        VALUES (:id,:source,:url,:area,:original,:sub_city,:type,:bedrooms,:size,
                            :confidence,'manual',:review,:photo,:description,:latitude,:longitude,:availability)
                        ON CONFLICT (source_url) DO NOTHING
                    """), {
                        "id": listing_id, "source": code, "url": url, "area": area,
                        "original": clean_text(row.get("neighbourhood")), "sub_city": sub_city,
                        "type": property_type, "bedrooms": bedrooms, "size": size,
                        "confidence": 0.75 if review_status == "eligible" else 0.4,
                        "review": review_status,
                        "photo": clean_text(row.get("photo_url")),
                        "description": clean_text(row.get("description")),
                        "latitude": row.get("latitude") if isinstance(row.get("latitude"), (int, float)) and -90 <= row["latitude"] <= 90 else None,
                        "longitude": row.get("longitude") if isinstance(row.get("longitude"), (int, float)) and -180 <= row["longitude"] <= 180 else None,
                        "availability": row.get("availability") if row.get("availability") in {"available", "closed", "unconfirmed"} else None,
                    })

                if captured is not None:
                    snapshot_version = f"additional-{dataset_version}-{code}-{captured.date().isoformat()}"
                    snapshot_id = uid(snapshot_version)
                    db.execute(text("""
                        INSERT INTO dataset_snapshots (id, source_code, captured_at, version, status)
                        VALUES (:id,:source,:captured,:version,'collected') ON CONFLICT (version) DO NOTHING
                    """), {"id": snapshot_id, "source": code, "captured": captured,
                          "version": snapshot_version})
                    db.execute(text("""
                        INSERT INTO listing_observations (listing_id,snapshot_id,price_amount,currency,price_period)
                        VALUES (:listing,:snapshot,:amount,:currency,'monthly')
                        ON CONFLICT (listing_id,snapshot_id) DO NOTHING
                    """), {"listing": listing_id, "snapshot": snapshot_id, "amount": amount, "currency": currency})

                if url in seen_urls:
                    status = "duplicate_url"
                seen_urls.add(url)

            db.execute(text("""
                INSERT INTO listing_import_occurrences
                  (dataset_version,row_number,source_code,source_url,listing_id,source_website,
                   mention_status,captured_at,payload)
                VALUES (:version,:row,:source,:url,:listing,:website,:status,:captured,CAST(:payload AS jsonb))
            """), {
                "version": dataset_version, "row": row_number, "source": code, "url": url,
                "listing": listing_id, "website": source_website, "status": status,
                "captured": captured, "payload": json.dumps(payload, ensure_ascii=False),
            })
            counts[status] += 1

    print(f"Additional listing snapshot {dataset_version}: {len(rows)} rows; " +
          ", ".join(f"{key}={value}" for key, value in sorted(counts.items())))


if __name__ == "__main__":
    import_rows()
