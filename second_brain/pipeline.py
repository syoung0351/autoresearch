"""High-level orchestration: research → vault write → graph build."""
from .config import Config
from .graph_bridge import build_graph, load_report
from .research import research_topic
from .security import safe_filename
from .templates import concept_note, graph_report_note, hub_note
from .vault import VaultClient


def run_research(topic: str, config: Config, verbose: bool = False) -> None:
    """Research a topic and write structured notes into the Obsidian vault."""
    if verbose:
        print(f"[1/3] Researching '{topic}' via Claude API...")
    result = research_topic(topic, config)

    folder = safe_filename(result.title)
    if verbose:
        print(f"[2/3] Writing {1 + len(result.concepts)} notes to vault folder '{folder}/'")

    with VaultClient(config) as vault:
        vault.write_note(
            f"{folder}/{safe_filename(result.title)}.md",
            hub_note(result),
        )
        for concept in result.concepts:
            name = safe_filename(concept["name"])
            vault.write_note(
                f"{folder}/{name}.md",
                concept_note(concept, result.title),
            )

    if verbose:
        print(
            f"[3/3] Done — hub note + {len(result.concepts)} concept notes "
            f"in '{folder}/'"
        )


def run_graph(config: Config, verbose: bool = False) -> None:
    """Build knowledge graph from vault and write the report back as a note."""
    if verbose:
        print("[1/2] Building knowledge graph (may take a minute)...")
    build_graph(config)

    report = load_report(config)
    vault_name = config.vault.name
    if verbose:
        print("[2/2] Writing graph report to vault...")

    with VaultClient(config) as vault:
        vault.write_note(
            "Graph Report.md",
            graph_report_note(report or "No report generated.", vault_name),
        )

    if verbose:
        print("Graph report written to 'Graph Report.md'")
