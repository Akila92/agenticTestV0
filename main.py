import os
import sys

import click
from dotenv import load_dotenv

load_dotenv("/Users/akilaek/myWork/projects/agenticTestV0/.env")

SUPPORTED_CITIES = [
    "helsinki", "espoo", "tampere", "vantaa", "oulu",
    "turku", "jyvaskyla", "lahti", "kuopio", "joensuu", "rovaniemi",
]


def _get_agent(local: bool = False, model: str = "llama3"):
    from agent.agent import PropertySearchAgent
    if local:
        click.echo(f"Using local Ollama model ({model})...\n")
        return PropertySearchAgent(mode="local", local_model=model)
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        click.echo("Error: DEEPSEEK_API_KEY not set. Use --local for Ollama.", err=True)
        sys.exit(1)
    return PropertySearchAgent(api_key=api_key, mode="hybrid", local_model=model)


@click.group()
def cli():
    """Finland Property Search Agent."""
    pass


@cli.command()
@click.option("--city", "-c", prompt="City", help=f"Finnish city. Supported: {', '.join(SUPPORTED_CITIES)}")
@click.option("--max-price", "-p", type=int, default=None, help="Max price in euros")
@click.option("--min-size", "-s", type=float, default=None, help="Min size in m²")
@click.option("--min-rooms", "-r", type=int, default=None, help="Min number of rooms")
@click.option("--max-results", type=int, default=20, show_default=True, help="Max listings to return")
@click.option("--local", "use_local", is_flag=True, default=False, help="Use local Ollama model (no API key needed)")
@click.option("--model", "-m", default="llama3", show_default=True, help="Ollama model for local mode")
@click.option("--sources", type=click.Choice(["oikotie", "etuovi", "both"]), default="both", show_default=True)
def search(city, max_price, min_size, min_rooms, max_results, use_local, model, sources):
    """Search for properties for sale in a Finnish city."""
    agent = _get_agent(local=use_local, model=model)

    criteria = [f"Find properties for sale in {city}"]
    if max_price:
        criteria.append(f"maximum price {max_price:,}€")
    if min_size:
        criteria.append(f"at least {min_size}m²")
    if min_rooms:
        criteria.append(f"at least {min_rooms} rooms")
    if sources != "both":
        criteria.append(f"search only {sources}")
    criteria.append(f"return top {max_results} results")

    query = ". ".join(criteria) + "."
    click.echo(f"Searching: {query}\n")

    result = agent.run(query)
    click.echo(result)


@cli.command()
@click.option("--local", "use_local", is_flag=True, default=False, help="Use local Ollama model (no API key needed)")
@click.option("--model", "-m", default="llama3", show_default=True, help="Ollama model for local mode")
def interactive(use_local, model):
    """Start an interactive chat session with the agent."""
    agent = _get_agent(local=use_local, model=model)
    click.echo("Finland Property Search Agent (type 'quit' to exit)\n")

    while True:
        try:
            query = click.prompt("You")
        except (EOFError, KeyboardInterrupt):
            break

        if query.strip().lower() in ("quit", "exit", "q"):
            break

        result = agent.run(query)
        click.echo(f"\nAgent:\n{result}\n")


if __name__ == "__main__":
    cli()
