TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_oikotie",
            "description": (
                "Search Oikotie.fi for properties FOR SALE in Finland using their JSON API. "
                "Faster than Etuovi — use this first. Returns raw listing data."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": (
                            "Finnish city in lowercase. Supported: helsinki, espoo, tampere, "
                            "vantaa, oulu, turku, jyvaskyla, lahti, kuopio, joensuu, rovaniemi."
                        ),
                    },
                    "max_price": {
                        "type": "integer",
                        "description": "Maximum asking price in euros.",
                    },
                    "min_size": {
                        "type": "number",
                        "description": "Minimum living area in square meters.",
                    },
                    "min_rooms": {
                        "type": "integer",
                        "description": "Minimum number of rooms.",
                    },
                    "building_types": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": (
                            "Building type codes: 1=kerrostalo, 2=rivitalo, "
                            "8=omakotitalo, 64=paritalo. Omit for all types."
                        ),
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "Max listings to return (default 48, max 120).",
                    },
                },
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_etuovi",
            "description": (
                "Search Etuovi.com for properties FOR SALE in Finland. "
                "Uses a headless browser if needed. Slower than search_oikotie — "
                "use for cross-verification or when Oikotie returns too few results."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "Finnish city in lowercase.",
                    },
                    "max_price": {
                        "type": "integer",
                        "description": "Maximum asking price in euros.",
                    },
                    "min_size": {
                        "type": "number",
                        "description": "Minimum living area in square meters.",
                    },
                    "max_pages": {
                        "type": "integer",
                        "description": "Pages to scrape (30 results/page, default 2).",
                    },
                },
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "filter_and_rank_listings",
            "description": (
                "Apply additional filters and sort a list of raw listings. "
                "Call this after fetching results to refine and rank them."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "listings": {
                        "type": "array",
                        "items": {"type": "object"},
                        "description": "Array of listing dicts from previous search calls.",
                    },
                    "max_price_per_sqm": {
                        "type": "integer",
                        "description": "Maximum euros per square meter.",
                    },
                    "max_build_year_age": {
                        "type": "integer",
                        "description": "Max building age in years (e.g. 30 means built after 1996).",
                    },
                    "sort_by": {
                        "type": "string",
                        "enum": [
                            "price_asc",
                            "price_desc",
                            "size_desc",
                            "price_per_sqm_asc",
                            "newest",
                        ],
                        "description": "Sort order (default: price_per_sqm_asc).",
                    },
                    "top_n": {
                        "type": "integer",
                        "description": "Return only top N results (default 10).",
                    },
                },
                "required": ["listings"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "summarize_market",
            "description": (
                "Compute market statistics for a set of listings: average/median price, "
                "price range, €/m², average size. Call after gathering results."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "listings": {
                        "type": "array",
                        "items": {"type": "object"},
                        "description": "Array of PropertyListing dicts to analyze.",
                    },
                    "city": {
                        "type": "string",
                        "description": "City name for the summary header.",
                    },
                },
                "required": ["listings", "city"],
            },
        },
    },
]
