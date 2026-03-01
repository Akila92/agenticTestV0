import json

from openai import OpenAI

VALID_CITIES = {
    "helsinki", "espoo", "tampere", "vantaa", "oulu",
    "turku", "jyvaskyla", "lahti", "kuopio", "joensuu", "rovaniemi",
}

BUILDING_TYPE_MAP = {
    "kerrostalo": 1,
    "rivitalo": 2,
    "omakotitalo": 8,
    "paritalo": 64,
}

EXTRACTION_SYSTEM_PROMPT = """You are a parameter extraction assistant for Finnish property search.

Given a natural language query about finding properties for sale in Finland, extract structured search parameters.

You MUST respond with a JSON object containing these fields:
- city: lowercase city name (one of: helsinki, espoo, tampere, vantaa, oulu, turku, jyvaskyla, lahti, kuopio, joensuu, rovaniemi). Default to "helsinki" if not specified.
- max_price: maximum price in euros as integer, or null. Convert shorthand: "250k" = 250000, "1.5M" = 1500000.
- min_size: minimum size in square meters as number, or null.
- min_rooms: minimum number of rooms as integer, or null. "3-bedroom" = 3, "two rooms" = 2.
- building_types: list of building type strings, or null. Map: "apartment"/"kerrostalo" = "kerrostalo", "row house"/"rivitalo" = "rivitalo", "detached"/"house"/"omakotitalo" = "omakotitalo", "semi-detached"/"paritalo" = "paritalo".
- sort_preference: one of "cheapest", "largest", "best_value", "newest", or null.
- sources: one of "oikotie", "etuovi", "both". Default "both".
- max_results: integer, default 20.

Respond with ONLY the JSON object, no explanation."""


def extract_search_params(
    user_query: str,
    client: OpenAI,
    model: str = "llama3",
) -> dict:
    """Use the LLM to extract structured search parameters from a natural language query."""
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
            {"role": "user", "content": user_query},
        ],
        response_format={"type": "json_object"},
        temperature=0.1,
    )

    raw = response.choices[0].message.content or "{}"
    try:
        params = json.loads(raw)
    except json.JSONDecodeError:
        params = {}

    return _validate_params(params)


def _validate_params(params: dict) -> dict:
    """Ensure extracted params are valid and apply defaults."""
    city = (params.get("city") or "helsinki").lower().strip()
    # Normalize common Finnish/Swedish variants
    city = city.replace("ä", "a").replace("ö", "o")
    if city not in VALID_CITIES:
        city = "helsinki"

    validated = {
        "city": city,
        "max_price": _safe_int(params.get("max_price")),
        "min_size": _safe_float(params.get("min_size")),
        "min_rooms": _safe_int(params.get("min_rooms")),
        "building_type_codes": None,
        "sort_preference": params.get("sort_preference"),
        "sources": params.get("sources", "both"),
        "max_results": _safe_int(params.get("max_results")) or 20,
    }

    bt = params.get("building_types")
    if bt and isinstance(bt, list):
        codes = [BUILDING_TYPE_MAP[t] for t in bt if t in BUILDING_TYPE_MAP]
        validated["building_type_codes"] = codes or None

    return validated


def _safe_int(val) -> int | None:
    if val is None:
        return None
    try:
        return int(val)
    except (ValueError, TypeError):
        return None


def _safe_float(val) -> float | None:
    if val is None:
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None
