import json
import re

from openai import OpenAI

from agent.llm_extractor import extract_search_params
from agent.tool_definitions import TOOLS
from agent.tool_executor import execute_tool

CLOUD_SYSTEM_PROMPT = """You are a Finnish real estate search assistant specializing in properties FOR SALE.

Your workflow:
1. Extract search parameters from the user's request (city, max_price, min_size, min_rooms, etc.)
2. Call search_oikotie first — it's faster (direct API, no browser).
3. If the user requests Etuovi specifically, or Oikotie returns fewer than 5 results, also call search_etuovi.
4. Call filter_and_rank_listings to sort and refine the raw results.
5. Call summarize_market on the filtered results to generate statistics.
6. Return a structured response with:
   - A market overview section (from summarize_market)
   - A numbered list of top matches with: address, rooms, size, price, €/m², build year, and URL
   - A brief observation about notable deals or trends

Present prices in euros (€). Use Finnish property terminology where helpful (e.g. kerrostalo, omakotitalo).
If the city isn't supported, tell the user which cities are available.
If no results are found, explain why and suggest alternatives (different city, higher budget, etc.)."""

LOCAL_SYSTEM_PROMPT = """You are a Finnish real estate search assistant. You have access to these tools:

TOOLS:
1. search_oikotie(city, max_price, min_size, min_rooms, max_results)
   - Searches Oikotie.fi for properties FOR SALE. Always call this first.
   - city: lowercase city name (helsinki, espoo, tampere, vantaa, oulu, turku, lahti, kuopio)

2. filter_and_rank_listings(listings, sort_by, top_n)
   - Filters and ranks listings. sort_by: "price_per_sqm_asc", "price_asc", "size_desc"
   - Call this after search_oikotie to get the best results.

3. summarize_market(listings, city)
   - Computes market stats (avg price, median, price range, avg size).

INSTRUCTIONS:
- To call a tool, output a line starting with TOOL_CALL: followed by JSON, like:
  TOOL_CALL: {"name": "search_oikotie", "args": {"city": "helsinki", "max_price": 300000}}
- Wait for the tool result, then continue.
- After getting all data, write a clear final answer with market overview and top listings.
- Always call tools in this order: search_oikotie → filter_and_rank_listings → summarize_market → final answer.
- Do not make up listings. Only use data from tool results."""

TOOL_CALL_RE = re.compile(r"TOOL_CALL:\s*(\{.*?\})", re.DOTALL)


class PropertySearchAgent:
    def __init__(self, api_key: str = None, mode: str = "hybrid", local_model: str = "llama3"):
        self.mode = mode
        if mode in ("hybrid", "cloud"):
            self.client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
            self.model = "deepseek-chat"
        else:  # local
            self.client = OpenAI(api_key="ollama", base_url="http://localhost:11434/v1")
            self.model = local_model

        # Local Ollama client for LLM-based parameter extraction (used by local & hybrid modes)
        self.local_client = OpenAI(api_key="ollama", base_url="http://localhost:11434/v1")
        self.extraction_model = local_model

    def run(self, user_query: str) -> str:
        if self.mode == "hybrid":
            return self._run_hybrid(user_query)
        if self.mode == "local":
            return self._run_local(user_query)
        return self._run_cloud(user_query)

    def _run_cloud(self, user_query: str) -> str:
        messages = [
            {"role": "system", "content": CLOUD_SYSTEM_PROMPT},
            {"role": "user", "content": user_query},
        ]
        while True:
            response = self.client.chat.completions.create(
                model=self.model,
                tools=TOOLS,
                messages=messages,
            )
            msg = response.choices[0].message
            messages.append(msg)
            finish_reason = response.choices[0].finish_reason

            if finish_reason == "stop":
                return msg.content or ""

            if finish_reason == "tool_calls":
                for tool_call in msg.tool_calls:
                    args = json.loads(tool_call.function.arguments)
                    result = execute_tool(tool_call.function.name, args)
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": result,
                    })
            else:
                break
        return "Search completed."

    def _scrape_with_llm_params(self, user_query: str) -> tuple[dict, list[dict], str]:
        """LLM extracts params -> code calls scrapers -> returns (params, filtered, data_block)."""
        import json as _json
        from scrapers.oikotie import search_oikotie, normalize_oikotie_card
        from scrapers.etuovi import search_etuovi, normalize_etuovi_card
        from agent.tool_executor import filter_and_rank, summarize_market

        # Step 1: LLM extracts structured parameters
        params = extract_search_params(
            user_query,
            client=self.local_client,
            model=self.extraction_model,
        )
        print(f"  [llm] Extracted params: {_json.dumps(params, indent=2)}")

        # Step 2: Call scrapers with extracted params
        all_listings = []

        if params["sources"] in ("oikotie", "both"):
            print(f"  [scraper] search_oikotie(city={params['city']}, "
                  f"max_price={params['max_price']}, min_size={params['min_size']}, "
                  f"min_rooms={params['min_rooms']})")
            cards = search_oikotie(
                city=params["city"],
                max_price=params["max_price"],
                min_size=params["min_size"],
                min_rooms=params["min_rooms"],
                building_types=params.get("building_type_codes"),
                max_results=params["max_results"],
            )
            all_listings.extend([normalize_oikotie_card(c).to_dict() for c in cards])

        if params["sources"] in ("etuovi", "both"):
            print(f"  [scraper] search_etuovi(city={params['city']}, "
                  f"max_price={params['max_price']}, min_size={params['min_size']})")
            try:
                etuovi_cards = search_etuovi(
                    city=params["city"],
                    max_price=params["max_price"],
                    min_size=params["min_size"],
                )
                all_listings.extend([normalize_etuovi_card(c).to_dict() for c in etuovi_cards])
            except Exception as e:
                print(f"  [scraper] Etuovi failed: {e}")

        # Step 3: Filter and rank
        sort_map = {
            "cheapest": "price_asc",
            "largest": "size_desc",
            "best_value": "price_per_sqm_asc",
            "newest": "newest",
        }
        sort_by = sort_map.get(params.get("sort_preference"), "price_per_sqm_asc")

        print(f"  [filter] filter_and_rank({len(all_listings)} listings, sort_by={sort_by})")
        filtered = _json.loads(filter_and_rank(all_listings, sort_by=sort_by, top_n=10))

        # Step 4: Market stats
        print(f"  [stats] summarize_market")
        stats = _json.loads(summarize_market(all_listings, params["city"].title()))

        # Step 5: Build data block for summarization
        listing_lines = []
        for i, l in enumerate(filtered, 1):
            listing_lines.append(
                f"{i}. {l.get('address', 'N/A')} | {l.get('rooms', '?')}h | "
                f"{l.get('size_sqm', '?')}m² | {l.get('price_eur', 0):,}€ | "
                f"{l.get('price_per_sqm', 0):.0f}€/m² | Built {l.get('build_year', '?')} | "
                f"{l.get('url', '')}"
            )

        data_block = (
            f"Market data for {params['city'].title()} (FOR SALE):\n"
            f"- Total listings found: {stats['count']}\n"
            f"- Average price: {stats['avg_price']:,.0f}€\n"
            f"- Median price: {stats['median_price']:,.0f}€\n"
            f"- Price range: {stats['min_price']:,.0f}€ – {stats['max_price']:,.0f}€\n"
            f"- Average price/m²: {stats['avg_price_per_sqm']:,.0f}€/m²\n"
            f"- Average size: {stats['avg_size']:.1f}m²\n\n"
            f"Top {len(filtered)} listings (sorted by {sort_by}):\n"
            + "\n".join(listing_lines)
        )

        return params, filtered, data_block

    def _run_hybrid(self, user_query: str) -> str:
        """LLM extract locally -> scrape -> DeepSeek cloud summarizes."""
        params, filtered, data_block = self._scrape_with_llm_params(user_query)

        if not filtered:
            return (f"No listings found in {params['city'].title()} matching your criteria. "
                    "Try increasing your budget, reducing minimum size, or searching a different city.")

        prompt = (
            f"The user asked: {user_query}\n\n"
            f"Here is the real data scraped from Finnish property sites:\n{data_block}\n\n"
            "Write a clear, friendly summary with:\n"
            "1. A market overview section\n"
            "2. A numbered list of the top listings with key details\n"
            "3. A short note on the best value deals\n"
            "Use only the data provided above. Do not invent listings."
        )

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.choices[0].message.content or ""

    def _run_local(self, user_query: str) -> str:
        """3-step local pipeline: LLM extract -> scrape -> LLM summarize."""
        params, filtered, data_block = self._scrape_with_llm_params(user_query)

        if not filtered:
            return (f"No listings found in {params['city'].title()} matching your criteria. "
                    "Try increasing your budget, reducing minimum size, or searching a different city.")

        prompt = (
            f"The user asked: {user_query}\n\n"
            f"Here is the real data scraped from Finnish property sites:\n{data_block}\n\n"
            "Write a clear, friendly summary with:\n"
            "1. A market overview section\n"
            "2. A numbered list of the top listings with key details\n"
            "3. A short note on the best value deals\n"
            "Use only the data provided above. Do not invent listings."
        )

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
        )
        reply = response.choices[0].message.content or ""
        # Strip <think> blocks from DeepSeek-R1 variants
        return re.sub(r"<think>.*?</think>", "", reply, flags=re.DOTALL).strip()


def _extract_param(text: str, options: list[str]) -> str | None:
    text_lower = text.lower()
    for opt in options:
        if opt in text_lower:
            return opt
    return None


def _extract_number(text: str, keywords: list[str]) -> float | None:
    text_lower = text.lower()
    for kw in keywords:
        idx = text_lower.find(kw)
        if idx == -1:
            continue
        # Look for a number near the keyword
        snippet = text[max(0, idx - 10): idx + 30]
        nums = re.findall(r"[\d,\.]+", snippet)
        for n in nums:
            try:
                val = float(n.replace(",", ""))
                if val > 0:
                    return val
            except ValueError:
                continue
    return None
