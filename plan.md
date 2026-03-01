# Finland Housing Agent — Project Summary

## Goal
A Python AI agent that searches Finnish property-for-sale websites and uses Claude to analyze and summarize results.

---

## Architecture

```
User (CLI)
    ↓
main.py  ←  click CLI (search / interactive commands)
    ↓
agent/agent.py  ←  Claude agentic loop (the "brain")
    ↓
agent/tool_executor.py  ←  routes Claude's tool calls
    ↓
scrapers/oikotie.py     scrapers/etuovi.py
(Oikotie JSON API)      (Playwright browser)
    ↓
models/listing.py  ←  normalized PropertyListing dataclass
```

---

## How It Works

1. **You run a search** via CLI, e.g.:
   ```bash
   python3 main.py search --city helsinki --max-price 300000 --min-rooms 2
   ```

2. **Claude receives your query** and decides which tools to call in what order:
   - `search_oikotie` — hits Oikotie's API for live listings
   - `search_etuovi` — scrapes Etuovi via headless browser (fallback/cross-check)
   - `filter_and_rank_listings` — sorts results by price/m², filters by age, etc.
   - `summarize_market` — computes avg price, median €/m², price range

3. **Claude returns a structured answer** — ranked listings + market overview

---

## Key Technical Discoveries

- **Oikotie's API** (`/api/cards`) requires authentication headers (`OTA-token`, `OTA-loaded`, `OTA-cuid`) that are dynamically extracted from meta tags on their homepage — without these you get a 401
- **Etuovi** is a JS-heavy React app; the scraper first tries a fast regex on the raw HTML for `window.__INITIAL_STATE__`, then falls back to Playwright headless browser if that fails
- Build year lives at `buildingData.year` in Oikotie's response (not `buildingData.buildYear`)

---

## Current Status

| Component | Status |
|---|---|
| Oikotie scraper | Working — pulling live listings |
| Etuovi scraper | Built — untested (needs browser run) |
| Claude agent loop | Built — blocked by no API credits |
| CLI | Working |
| Filter/rank/summarize tools | Working (tested with mock data) |

**Blocker**: The Anthropic API key has no credits. Once topped up at console.anthropic.com, the full agent will work end-to-end.
