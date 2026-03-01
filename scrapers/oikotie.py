import json
import time
from typing import Optional

import requests
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

from models.listing import PropertyListing

BASE_URL = "https://asunnot.oikotie.fi/api/cards"
SITE_URL = "https://asunnot.oikotie.fi/myytavat-asunnot"

_BASE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "fi-FI,fi;q=0.9,en;q=0.8",
}

OIKOTIE_LOCATIONS: dict[str, list] = {
    "helsinki":   [["64",  "6", "Helsinki"]],
    "espoo":      [["49",  "6", "Espoo"]],
    "tampere":    [["837", "6", "Tampere"]],
    "vantaa":     [["92",  "6", "Vantaa"]],
    "oulu":       [["564", "6", "Oulu"]],
    "turku":      [["853", "6", "Turku"]],
    "jyvaskyla":  [["179", "6", "Jyväskylä"]],
    "jyväskylä":  [["179", "6", "Jyväskylä"]],
    "lahti":      [["398", "6", "Lahti"]],
    "kuopio":     [["297", "6", "Kuopio"]],
    "joensuu":    [["167", "6", "Joensuu"]],
    "rovaniemi":  [["698", "6", "Rovaniemi"]],
}


def _get_ota_session() -> tuple[requests.Session, dict]:
    """Fetch the OTA authentication headers by loading the main page."""
    s = requests.Session()
    s.headers.update(_BASE_HEADERS)
    resp = s.get(SITE_URL, timeout=15)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "lxml")
    api_token = (soup.find("meta", {"name": "api-token"}) or {}).get("content", "")
    cuid = (soup.find("meta", {"name": "cuid"}) or {}).get("content", "")
    loaded = (soup.find("meta", {"name": "loaded"}) or {}).get("content", "")

    ota_headers = {
        "OTA-token": api_token,
        "OTA-loaded": loaded,
        "OTA-cuid": cuid,
        "Accept": "application/json",
        "Referer": SITE_URL,
    }
    return s, ota_headers


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _fetch_page(session: requests.Session, ota_headers: dict, params: dict) -> dict:
    resp = session.get(BASE_URL, params=params, headers=ota_headers, timeout=15)
    resp.raise_for_status()
    return resp.json()


def search_oikotie(
    city: str,
    max_price: Optional[int] = None,
    min_size: Optional[float] = None,
    min_rooms: Optional[int] = None,
    building_types: Optional[list[int]] = None,
    max_results: int = 48,
) -> list[dict]:
    session, ota_headers = _get_ota_session()

    location = OIKOTIE_LOCATIONS.get(city.lower())
    params: dict = {
        "cardType": 100,  # for-sale
        "limit": 24,
        "sortBy": "published_desc",
    }
    if location:
        params["locations"] = json.dumps(location)
    if max_price:
        params["priceMax"] = max_price
    if min_size:
        params["sizeMin"] = min_size
    if min_rooms:
        for r in range(min_rooms, min_rooms + 4):
            params.setdefault("roomCount[]", []).append(r)
    if building_types:
        params["buildingType[]"] = building_types

    all_cards: list[dict] = []
    for offset in range(0, max_results, 24):
        params["offset"] = offset
        data = _fetch_page(session, ota_headers, dict(params))
        cards = data.get("cards", [])
        all_cards.extend(cards)
        if len(cards) < 24:
            break
        time.sleep(1.5)

    return all_cards[:max_results]


def _extract_image(images) -> Optional[str]:
    if not images:
        return None
    if isinstance(images, dict):
        return images.get("wide") or images.get("full") or next(iter(images.values()), None)
    if isinstance(images, list) and images:
        first = images[0]
        return first.get("url") or first.get("wide") if isinstance(first, dict) else str(first)
    return None


def _parse_price(value) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    # Strip non-numeric chars (spaces, €, non-breaking spaces)
    cleaned = "".join(c for c in str(value) if c.isdigit())
    return int(cleaned) if cleaned else None


def normalize_oikotie_card(card: dict) -> PropertyListing:
    card_id = str(card.get("id", ""))
    url = card.get("url", "")
    if url and not url.startswith("http"):
        url = f"https://asunnot.oikotie.fi{url}"

    # Extract location info from buildingData
    building = card.get("buildingData") or {}
    coords = card.get("coordinates") or {}

    return PropertyListing(
        listing_id=card_id,
        source="oikotie",
        url=url,
        city=building.get("city", ""),
        district=building.get("district"),
        postal_code=building.get("postalCode"),
        address=building.get("address"),
        property_type=building.get("buildingType"),
        rooms=card.get("rooms"),
        room_configuration=card.get("roomConfiguration"),
        size_sqm=card.get("size"),
        build_year=building.get("year"),
        floor=building.get("floor"),
        floors_total=building.get("floorCount"),
        price_eur=_parse_price(card.get("price")),
        description=card.get("description"),
        image_url=_extract_image(card.get("images")),
        published_at=card.get("published"),
        broker_name=(card.get("realtor") or {}).get("name"),
        latitude=coords.get("latitude"),
        longitude=coords.get("longitude"),
    )
