"""Find current rental records and optionally answer general questions with Gemini."""
import difflib
import json
import os
import re

AREA_ALIASES = {
    "ቦሌ":"bole", "አያት":"ayat", "ሲኤምሲ":"cmc", "ሳሪስ":"saris",
    "መገናኛ":"megenagna", "ካዛንቺስ":"kazanchis", "ሰሚት":"summit",
    "ገርጂ":"gerji", "ለቡ":"lebu", "ፒያሳ":"piazza", "ላፍቶ":"lafto",
    "ጀሞ":"jemo", "ሳርቤት":"sarbet", "ፊጋ":"figa",
}
TYPE_WORDS = {
    "apartment":"apartment", "apartments":"apartment", "apartama":"apartment",
    "apartament":"apartment", "appartment":"apartment", "apt":"apartment", "flat":"apartment",
    "condo":"condominium", "condominium":"condominium", "condominiums":"condominium",
    "house":"house", "houses":"house", "villa":"house",
    "አፓርታማ":"apartment", "ቤት":"house",
}

def search_terms(message, homes):
    query = message.casefold()
    for local, english in AREA_ALIASES.items():
        query = query.replace(local, english)
    words = re.findall(r"[\w]+", query, flags=re.UNICODE)
    areas = {str(h.get("area") or "").casefold() for h in homes} - {""}
    area_words = {w for a in areas for w in a.split() if len(w) >= 4}
    normalized = []
    for word in words:
        if word not in TYPE_WORDS and word not in area_words and len(word) >= 4:
            match = difflib.get_close_matches(word, list(TYPE_WORDS) + list(area_words), n=1, cutoff=.72)
            word = match[0] if match else word
        normalized.append(word)
    normalized_query = " ".join(normalized)
    named = [a for a in sorted(areas, key=len, reverse=True)
             if re.search(r"\b" + re.escape(a) + r"\b", normalized_query)]
    # A full area name takes precedence over its shorter prefix.
    named = [a for a in named if not any(b != a and b.startswith(a + " ") for b in named)]
    kinds = {TYPE_WORDS[w] for w in normalized if w in TYPE_WORDS}
    bed = re.search(r"(\d+)\s*[- ]?\s*(?:bed(?:room)?s?|br)\b", query)
    if not bed:
        bed = re.search(r"(\d+)\s*(?:መኝታ|መኝታዎች)", query)
    budget = re.search(r"(?:under|below|up to|budget(?: of)?|less than|max(?:imum)?|እስከ)\s*([\d,]+(?:\.\d+)?)\s*(k)?", query)
    maximum = float(budget.group(1).replace(",", "")) * (1000 if budget.group(2) else 1) if budget else None
    return named, kinds, int(bed.group(1)) if bed else None, maximum

def select_listings(message, homes):
    named, kinds, beds, maximum = search_terms(message, homes)
    selected = []
    for h in homes:
        if h.get("currency") != "ETB" or not h.get("source_url"):
            continue
        area = str(h.get("area") or "").casefold()
        if named and not any(area == a or area.startswith(a + " ") for a in named):
            continue
        if named:
            slug = re.sub(r"[^a-z0-9]+", " ", h.get("source_url", "").casefold())
            mentioned = {a for a in AREA_ALIASES.values() if re.search(r"\b" + re.escape(a) + r"\b", slug)}
            if mentioned and not any(a in mentioned or any(a.startswith(m + " ") for m in mentioned) for a in named):
                continue
        if kinds and h.get("property_type") not in kinds:
            continue
        if beds is not None and h.get("bedrooms") != beds:
            continue
        price = h.get("price_amount")
        if maximum is not None and (price is None or float(price) > maximum):
            continue
        selected.append(h)
    return selected[:12]

def number(value):
    return float(value) if value is not None else None

def listing_card(h):
    refs = h.get("adverts") or [{"source_url": h.get("source_url"), "price_amount": h.get("price_amount"),
                                 "currency": h.get("currency"), "mention_count": h.get("advert_count", 1)}]
    return {
        **{k: h.get(k) for k in ("area", "sub_city", "property_type", "bedrooms", "bathrooms",
                                "floor", "photo_url", "features")},
        "size_m2": number(h.get("size_m2")), "price_amount": number(h.get("price_amount")),
        "currency": h.get("currency"), "captured_at": str(h.get("captured_at") or "")[:10],
        "advert_count": h.get("advert_count") or 1,
        "adverts": [{"source_url": a.get("source_url"), "price_amount": number(a.get("price_amount")),
                     "currency": a.get("currency"), "mention_count": a.get("mention_count") or 1}
                    for a in refs if a.get("source_url")],
    }

def generate_reply(message, matches):
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Gemini is not configured.")
    from google import genai
    from google.genai import types
    records = [{k: h.get(k) for k in ("area", "property_type", "bedrooms", "bathrooms",
                                      "size_m2", "price_amount", "currency", "features", "captured_at")}
               for h in matches]
    client = genai.Client(api_key=key, http_options=types.HttpOptions(
        timeout=25000, retry_options=types.HttpRetryOptions(attempts=1)))
    try:
        response = client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            contents=json.dumps({"question": message, "listings": records}, default=str, ensure_ascii=False),
            config=types.GenerateContentConfig(
                system_instruction="You are Mircha Bete's rental assistant. Reply in the user's language. "
                "Use only supplied records for property facts. Summarize the matches in one or two "
                "plain-text sentences. The interface displays the individual cards, so avoid repeating "
                "the full list. Do not state numeric prices, ranges, counts or property details "
                "in the summary. The cards show those values. Say listings are matched. "
                "Do not add routine availability disclaimers. Do not claim live availability "
                "or invent details or contacts. If asked to verify availability, explain the source can confirm it. "
                "If no records match, say so and suggest broader filters. For general questions, "
                "give brief rental guidance. Keep the reply concise.",
                max_output_tokens=700))
        reply = (response.text or "").strip()
        if not reply:
            raise RuntimeError("Gemini returned no text.")
        return reply
    finally:
        client.close()

def answer(message, homes):
    if not message.strip() or len(message) > 1000:
        raise ValueError("Enter a question of up to 1000 characters.")
    named, kinds, beds, maximum = search_terms(message, homes)
    words = set(re.findall(r"[A-Za-z]+", message.casefold()))
    wants_listings = bool(named or kinds or beds is not None or maximum is not None
                          or words.intersection({"rent","rental","property","properties","home","homes","available","availability","listings"}))
    matches = select_listings(message, homes) if wants_listings else []
    cards = [listing_card(h) for h in matches]
    try:
        reply = generate_reply(message, matches)
        ai_status = "ok"
    except Exception:
        ai_status = "unavailable"
        if matches:
            reply = "Gemini is temporarily unavailable. Matching listings are shown below."
        elif wants_listings:
            reply = "No matching listings were found. Try a broader area, property type or budget."
        else:
            reply = "Gemini is temporarily unavailable. Enter an area, property type or budget to find listings."
    return {"reply": reply, "listings": cards, "sources": [], "ai_status": ai_status}
