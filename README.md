# Finland Property Search Agent

An agentic property search tool for the Finnish real estate market. Scrapes listings from Oikotie and Etuovi, uses an LLM to extract search parameters from natural language queries, and returns ranked results with market statistics.

## Modes

| Mode | LLM for extraction | LLM for summary | Requires |
|---|---|---|---|
| **Local** | Ollama (local) | Ollama (local) | Ollama running |
| **Hybrid** | Ollama (local) | DeepSeek (cloud) | Ollama + DeepSeek API key |
| **Cloud** | — | DeepSeek (cloud) | DeepSeek API key |

## Requirements

- Python 3.11+
- [Ollama](https://ollama.com) running locally (for local/hybrid modes)
- DeepSeek API key (for hybrid/cloud modes)

```bash
pip install -r requirements.txt
playwright install chromium
```

## Setup

```bash
cp .env.example .env
# Add your DEEPSEEK_API_KEY to .env (only needed for hybrid/cloud mode)
```

Pull a model for local use:

```bash
ollama pull llama3        # default
ollama pull mistral:7b    # or any other model
```

## CLI Usage

```bash
# Local mode (no API key needed)
python3 main.py search --city helsinki --local

# Local with a specific Ollama model
python3 main.py search --city tampere --local --model mistral:7b

# Hybrid mode (local extraction + DeepSeek cloud summary)
python3 main.py search --city espoo

# Interactive chat
python3 main.py interactive --local
```

### Search options

| Flag | Description | Default |
|---|---|---|
| `--city` / `-c` | Finnish city | (prompted) |
| `--max-price` / `-p` | Max price in € | — |
| `--min-size` / `-s` | Min size in m² | — |
| `--min-rooms` / `-r` | Min number of rooms | — |
| `--max-results` | Max listings to return | 20 |
| `--sources` | `oikotie`, `etuovi`, or `both` | `both` |
| `--local` | Use local Ollama model | false |
| `--model` / `-m` | Ollama model name | `llama3` |

### Supported cities

`helsinki`, `espoo`, `tampere`, `vantaa`, `oulu`, `turku`, `jyvaskyla`, `lahti`, `kuopio`, `joensuu`, `rovaniemi`

## REST API

Start the FastAPI server:

```bash
uvicorn server:app --reload
```

| Endpoint | Method | Description |
|---|---|---|
| `/` | GET | Health check |
| `/cities` | GET | List supported cities |
| `/extract` | POST | Extract search params from a query |
| `/search` | POST | Run a full property search |

**Example:**

```bash
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "2 bedroom apartment in tampere under 200k"}'
```

## Project Structure

```
agent/
  agent.py          # PropertySearchAgent (local / hybrid / cloud modes)
  llm_extractor.py  # LLM-based query → structured params extraction
  tool_definitions.py
  tool_executor.py
scrapers/
  oikotie.py        # Oikotie.fi scraper
  etuovi.py         # Etuovi.com scraper (Playwright)
models/
  listing.py        # Listing dataclass
utils/
  formatters.py
main.py             # CLI entry point
server.py           # FastAPI REST API
```
