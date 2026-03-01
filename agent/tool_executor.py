import json
import statistics
from datetime import datetime, timezone

from scrapers.oikotie import search_oikotie, normalize_oikotie_card
from scrapers.etuovi import search_etuovi, normalize_etuovi_card
from utils.formatters import listings_to_json_str


def execute_tool(name: str, inputs: dict) -> str:
    try:
        if name == "search_oikotie":
            raw = search_oikotie(**inputs)
            listings = [normalize_oikotie_card(c).to_dict() for c in raw]
            return listings_to_json_str(listings)

        elif name == "search_etuovi":
            raw = search_etuovi(**inputs)
            listings = [normalize_etuovi_card(c).to_dict() for c in raw]
            return listings_to_json_str(listings)

        elif name == "filter_and_rank_listings":
            return filter_and_rank(**inputs)

        elif name == "summarize_market":
            return summarize_market(**inputs)

        else:
            return json.dumps({"error": f"Unknown tool: {name}"})

    except Exception as e:
        return json.dumps({"error": str(e), "tool": name})


def filter_and_rank(
    listings: list[dict],
    max_price_per_sqm: int | None = None,
    max_build_year_age: int | None = None,
    sort_by: str = "price_per_sqm_asc",
    top_n: int = 10,
) -> str:
    current_year = datetime.now(timezone.utc).year
    filtered = []

    for l in listings:
        if max_price_per_sqm and l.get("price_per_sqm"):
            if l["price_per_sqm"] > max_price_per_sqm:
                continue
        if max_build_year_age and l.get("build_year"):
            if current_year - l["build_year"] > max_build_year_age:
                continue
        filtered.append(l)

    sort_key_map = {
        "price_asc": lambda x: x.get("price_eur") or float("inf"),
        "price_desc": lambda x: -(x.get("price_eur") or 0),
        "size_desc": lambda x: -(x.get("size_sqm") or 0),
        "price_per_sqm_asc": lambda x: x.get("price_per_sqm") or float("inf"),
        "newest": lambda x: x.get("published_at") or "",
    }
    key_fn = sort_key_map.get(sort_by, sort_key_map["price_per_sqm_asc"])
    filtered.sort(key=key_fn)

    return listings_to_json_str(filtered[:top_n])


def summarize_market(listings: list[dict], city: str) -> str:
    prices = [l["price_eur"] for l in listings if l.get("price_eur")]
    ppsqm = [l["price_per_sqm"] for l in listings if l.get("price_per_sqm")]
    sizes = [l["size_sqm"] for l in listings if l.get("size_sqm")]

    stats = {
        "city": city,
        "count": len(listings),
        "avg_price": statistics.mean(prices) if prices else 0,
        "median_price": statistics.median(prices) if prices else 0,
        "min_price": min(prices) if prices else 0,
        "max_price": max(prices) if prices else 0,
        "avg_price_per_sqm": statistics.mean(ppsqm) if ppsqm else 0,
        "median_price_per_sqm": statistics.median(ppsqm) if ppsqm else 0,
        "avg_size": statistics.mean(sizes) if sizes else 0,
    }
    return json.dumps(stats, ensure_ascii=False)
