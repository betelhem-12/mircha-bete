"""Expose only structured property features from unstructured listing text."""
import re

FEATURES = {
    "furnished": r"\bfurnished\b",
    "balcony": r"\bbalcon(?:y|ies)\b",
    "elevator": r"\b(?:elevator|lift)\b",
    "parking": r"\b(?:parking|garage)\b",
    "generator": r"\bgenerator\b",
    "kitchen": r"\bkitchen\b",
    "laundry": r"\blaundry\b",
    "garden": r"\bgarden\b",
    "security": r"\bsecurity\b",
    "water": r"\b(?:water supply|water tank)\b",
}


def listing_features(description):
    text = str(description or "").lower()
    found = []
    for name, pattern in FEATURES.items():
        for match in re.finditer(pattern, text):
            before = text[max(0, match.start()-22):match.start()]
            if not re.search(r"\b(?:no|not|without|un)\s+(?:\w+\s+)?$", before):
                found.append(name)
                break
    return found


def public_listing(value):
    if isinstance(value, list):
        return [public_listing(item) for item in value]
    if isinstance(value, dict):
        result = {key: public_listing(item) for key, item in value.items() if key not in {"description", "availability"}}
        if "description" in value:
            result["features"] = listing_features(value["description"])
        return result
    return value
