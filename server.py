from fastapi import FastAPI
from pydantic import BaseModel
from openai import OpenAI

from agent.agent import PropertySearchAgent
from agent.llm_extractor import extract_search_params, VALID_CITIES

app = FastAPI(title="Finland Property Search API")

# Default agent using local Ollama
_agent = PropertySearchAgent(mode="local", local_model="llama3")
_ollama_client = OpenAI(api_key="ollama", base_url="http://localhost:11434/v1")


class SearchRequest(BaseModel):
    query: str
    model: str = "llama3"


class ExtractRequest(BaseModel):
    query: str
    model: str = "llama3"


@app.get("/")
def health():
    return {"status": "ok", "service": "finland-property-search"}


@app.get("/cities")
def cities():
    return {"cities": sorted(VALID_CITIES)}


@app.post("/extract")
def extract(req: ExtractRequest):
    params = extract_search_params(req.query, client=_ollama_client, model=req.model)
    return {"query": req.query, "params": params}


@app.post("/search")
def search(req: SearchRequest):
    result = _agent.run(req.query)
    return {"query": req.query, "result": result}
