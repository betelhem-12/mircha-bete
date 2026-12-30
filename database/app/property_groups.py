"""Conservative matching of adverts using photo similarity and home details."""
from collections import defaultdict, Counter
import re
from urllib.parse import urlsplit


def photo_groups(rows, enrichment):
    rows = list(rows)
    descriptions = Counter(
        re.sub(r"\s+", " ", enrichment.get(r.get("source_url") or r.get("advert_link"), {}).get("description")
               or r.get("description") or "").strip().casefold() for r in rows
    )
    buckets = defaultdict(list)
    for row in rows:
        url = row.get("source_url") or row.get("advert_link")
        info = enrichment.get(url, {})
        image = info.get("visual_hash") or info.get("photo_hash")
        description = re.sub(r"\s+", " ", info.get("description") or row.get("description") or "").strip().casefold()
        property_id = re.search(r"property\s*id\s*[:#-]?\s*([a-z]{1,5}\d{2,})", description)
        url = row.get("source_url") or row.get("advert_link") or ""
        reference = (urlsplit(url).hostname, property_id.group(1)) if property_id else None
        area = (row.get("area") or row.get("neighbourhood") or "").strip().casefold()
        if not area and reference:
            area = "reference:" + str(reference)
        kind = (row.get("property_type") or "").strip().casefold()
        beds = row.get("bedrooms")
        if (image or reference or len(description) >= 120) and area and kind and beds is not None:
            buckets[(area, kind, beds)].append((row, info, description, reference))
    result = []
    for bucket in buckets.values():
        groups = []
        for row, info, description, reference in bucket:
            size = row.get("size_m2") or row.get("size_sqm")
            for group in groups:
                first, match, other_description, other_reference = group[0]
                other_size = first.get("size_m2") or first.get("size_sqm")
                if size and other_size and float(size) != float(other_size):
                    continue
                same = info.get("photo_hash") and info.get("photo_hash") == match.get("photo_hash")
                same = same or bool(reference and reference == other_reference)
                same = same or bool(len(description) >= 120 and descriptions[description] == 2 and description == other_description)
                if not same and info.get("visual_hash") and match.get("visual_hash"):
                    same = (int(info["visual_hash"],16) ^ int(match["visual_hash"],16)).bit_count() <= 2
                if same:
                    group.append((row, info, description, reference))
                    break
            else:
                groups.append([(row, info, description, reference)])
        result.extend([entry[0] for entry in group] for group in groups if len(group) > 1)
    return result
