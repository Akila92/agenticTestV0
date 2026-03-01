import json
from typing import Any


def listings_to_json_str(listings: list[dict]) -> str:
    return json.dumps(listings, ensure_ascii=False, default=str)


def format_table(listings: list[dict]) -> str:
    try:
        from tabulate import tabulate
    except ImportError:
        return listings_to_json_str(listings)

    rows = []
    for l in listings:
        rows.append([
            l.get("source", "").upper(),
            l.get("address") or l.get("city", ""),
            l.get("rooms", ""),
            f"{l.get('size_sqm', '')}m²" if l.get("size_sqm") else "",
            f"{l.get('price_eur', 0):,}€" if l.get("price_eur") else "",
            f"{l.get('price_per_sqm', 0):.0f}€/m²" if l.get("price_per_sqm") else "",
            str(l.get("build_year", "")),
        ])

    headers = ["Source", "Address", "Rooms", "Size", "Price", "€/m²", "Built"]
    return tabulate(rows, headers=headers, tablefmt="rounded_outline")


def format_market_summary(stats: dict) -> str:
    lines = [
        f"  Listings found:     {stats.get('count', 0)}",
        f"  Average price:      {stats.get('avg_price', 0):,.0f}€",
        f"  Median price:       {stats.get('median_price', 0):,.0f}€",
        f"  Price range:        {stats.get('min_price', 0):,.0f}€ – {stats.get('max_price', 0):,.0f}€",
        f"  Avg price/m²:       {stats.get('avg_price_per_sqm', 0):,.0f}€/m²",
        f"  Avg size:           {stats.get('avg_size', 0):.1f}m²",
    ]
    return "\n".join(lines)
