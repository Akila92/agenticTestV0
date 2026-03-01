import asyncio
import json
import random
import re
import time
from typing import Optional

import requests
from bs4 import BeautifulSoup

from models.listing import PropertyListing

ETUOVI_CITY_SLUGS: dict[str, str] = {
    "helsinki":  "helsinki",
    "espoo":     "espoo",
    "tampere":   "tampere",
    "vantaa":    "vantaa",
    "oulu":      "oulu",
    "turku":     "turku",
    "jyvaskyla": "jyvaskyla",
    "jyväskylä": "jyvaskyla",
    "lahti":     "lahti",
    "kuopio":    "kuopio",
    "joensuu":   "joensuu",
    "rovaniemi": "rovaniemi",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "fi-FI,fi;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

_INITIAL_STATE_RE = re.compile(
    r"window\.__INITIAL_STATE__\s*=\s*(\{.+?\});\s*</script>",
    re.DOTALL,
)


def _extract_state_from_html(html: str) -> Optional[dict]:
    match = _INITIAL_STATE_RE.search(html)
    if not match:
        return None
    try:
        return json.loads(match.group(1))
    except json.JSONDecodeError:
        return None


def _fetch_page_requests(url: str) -> Optional[list[dict]]:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        state = _extract_state_from_html(resp.text)
        if state:
            return (
                state.get("announcementListV3", {}).get("searchResults")
                or state.get("announcementList", {}).get("announcements")
            )
    except Exception:
        pass
    return None


async def _fetch_page_playwright(url: str) -> Optional[list[dict]]:
    try:
        from playwright.async_api import async_playwright
        from playwright_stealth import stealth_async

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent=HEADERS["User-Agent"],
                viewport={"width": 1280, "height": 800},
                locale="fi-FI",
            )
            page = await context.new_page()
            await stealth_async(page)
            await page.goto(url, wait_until="networkidle", timeout=30000)
            state = await page.evaluate("() => window.__INITIAL_STATE__")
            await browser.close()

        if state:
            return (
                state.get("announcementListV3", {}).get("searchResults")
                or state.get("announcementList", {}).get("announcements")
            )
    except Exception:
        pass
    return None


def search_etuovi(
    city: str,
    max_price: int | None = None,
    min_size: float | None = None,
    max_pages: int = 2,
) -> list[dict]:
    slug = ETUOVI_CITY_SLUGS.get(city.lower(), city.lower())
    base_url = f"https://www.etuovi.com/myytavat-asunnot/{slug}"

    # Build query params for filters
    query_parts = []
    if max_price:
        query_parts.append(f"hintaMax={max_price}")
    if min_size:
        query_parts.append(f"pintaAlaMin={min_size:.0f}")
    query_string = "&".join(query_parts)

    all_listings: list[dict] = []

    for page_num in range(1, max_pages + 1):
        if page_num == 1:
            url = base_url
            if query_string:
                url += f"?{query_string}"
        else:
            url = f"{base_url}?sivu={page_num}"
            if query_string:
                url += f"&{query_string}"

        # Try fast path first (requests + regex)
        results = _fetch_page_requests(url)

        # Fall back to Playwright if regex didn't find state
        if results is None:
            results = asyncio.run(_fetch_page_playwright(url))

        if not results:
            break

        all_listings.extend(results)
        time.sleep(random.uniform(2.0, 3.5))

    return all_listings


def _parse_city(address_line2: str) -> str:
    parts = address_line2.strip().split()
    # Format is typically "00100 Helsinki"
    return " ".join(parts[1:]) if len(parts) > 1 else address_line2


def _parse_postal(address_line2: str) -> Optional[str]:
    parts = address_line2.strip().split()
    return parts[0] if parts and parts[0].isdigit() else None


def normalize_etuovi_card(card: dict) -> PropertyListing:
    address_line2 = card.get("addressLine2", "")
    friendly_id = card.get("friendlyId", "")
    card_id = str(card.get("id") or friendly_id)

    url = card.get("url", "")
    if url and not url.startswith("http"):
        url = f"https://www.etuovi.com{url}"
    elif not url and friendly_id:
        url = f"https://www.etuovi.com/kohde/{friendly_id}"

    return PropertyListing(
        listing_id=card_id,
        source="etuovi",
        url=url,
        city=_parse_city(address_line2),
        postal_code=_parse_postal(address_line2),
        address=card.get("addressLine1"),
        rooms=card.get("roomCount"),
        size_sqm=card.get("area"),
        price_eur=int(card["searchPrice"]) if card.get("searchPrice") else None,
        build_year=card.get("constructionFinishedYear"),
        latitude=card.get("latitude"),
        longitude=card.get("longitude"),
        image_url=card.get("mainImageUri"),
        broker_name=(card.get("office") or {}).get("name"),
    )
