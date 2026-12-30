"""Apply downloaded listing metadata and group matching-photo adverts."""
import json
from pathlib import Path
from sqlalchemy import text
from .database import engine
from .property_groups import photo_groups

def apply():
    path = Path(__file__).resolve().parents[1] / "data" / "listing_enrichment.json"
    if not path.exists():
        return
    enrichment = json.loads(path.read_text(encoding="utf8"))
    with engine.begin() as db:
        originals = json.loads((path.parent / "adverts.json").read_text(encoding="utf8"))
        for number, row in enumerate(originals, 1):
            url = row.get("source_url")
            if not url:
                continue
            db.execute(text("""INSERT INTO listing_import_occurrences
                (dataset_version,row_number,source_code,source_url,listing_id,mention_status,payload)
                SELECT 'original-adverts-v1',:number,source_code,source_url,id,'imported',CAST(:payload AS jsonb)
                FROM listings WHERE source_url=:url
                ON CONFLICT (dataset_version,row_number) DO NOTHING"""),
                {"number":number, "url":url, "payload":json.dumps(row, ensure_ascii=False)})
        for url, info in enrichment.items():
            db.execute(text("""UPDATE listings SET
                photo_url=COALESCE(:photo,photo_url), description=COALESCE(:description,description)
                WHERE source_url=:url"""),
                {"url":url, "photo":info.get("photo_url"), "description":info.get("description")})
        rows = [dict(r) for r in db.execute(text("""
            SELECT id, source_url, area, property_type, bedrooms, size_m2, description FROM listings
            WHERE review_status <> 'excluded'
        """)).mappings()]
        decisions = {str(r[0]) for r in db.execute(text("SELECT candidate_id FROM duplicate_decisions"))}
        for group in photo_groups(rows, enrichment):
            available = sorted((r for r in group if str(r["id"]) not in decisions), key=lambda r:r["source_url"])
            if len(available) < 2:
                continue
            canonical = available[0]["id"]
            for row in available[1:]:
                db.execute(text("""INSERT INTO duplicate_decisions
                    (candidate_id,canonical_id,decision,reason)
                    VALUES (:candidate,:canonical,'duplicate','matching_attributes')
                    ON CONFLICT (candidate_id) DO NOTHING"""),
                    {"candidate":row["id"], "canonical":canonical})
    print("Listing photos and matching-photo groups applied.")

if __name__ == "__main__":
    apply()
