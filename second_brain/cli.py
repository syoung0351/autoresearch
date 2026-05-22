"""CLI entry point for second-brain.

Subcommands:
  research <topic>   Research a topic and add structured notes to your vault
  graph              Build knowledge graph from vault, write report note
  query <question>   Query the knowledge graph
  search <query>     Full-text search across vault notes
  config             View or update configuration
"""
import argparse
import sys

from .config import Config
from .graph_bridge import GraphifyError, query_graph
from .pipeline import run_graph, run_research
from .security import validate_query, validate_topic
from .vault import VaultClient, VaultError


def _err(msg: str) -> int:
    print(f"Error: {msg}", file=sys.stderr)
    return 1


def cmd_research(args: argparse.Namespace, config: Config) -> int:
    try:
        topic = validate_topic(" ".join(args.topic))
        run_research(topic, config, verbose=not args.quiet)
        return 0
    except (ValueError, VaultError, GraphifyError, EnvironmentError, RuntimeError) as e:
        return _err(str(e))


def cmd_graph(args: argparse.Namespace, config: Config) -> int:
    try:
        run_graph(config, verbose=not args.quiet)
        return 0
    except (ValueError, GraphifyError, VaultError, EnvironmentError) as e:
        return _err(str(e))


def cmd_query(args: argparse.Namespace, config: Config) -> int:
    try:
        question = validate_query(" ".join(args.question))
        answer = query_graph(config, question)
        print(answer)
        return 0
    except (ValueError, GraphifyError, EnvironmentError) as e:
        return _err(str(e))


def cmd_search(args: argparse.Namespace, config: Config) -> int:
    try:
        query = validate_query(" ".join(args.query))
        with VaultClient(config) as vault:
            results = vault.search(query)
        if not results:
            print("No results found.")
            return 0
        for r in results:
            score = r.get("score", 0.0)
            path = r.get("path", "unknown")
            print(f"  {path}  (score: {score:.2f})")
        return 0
    except (ValueError, VaultError, EnvironmentError) as e:
        return _err(str(e))


def cmd_config(args: argparse.Namespace, config: Config) -> int:
    changed = False
    if args.vault:
        config.vault_path = args.vault
        changed = True
    if args.mcpvault_bin:
        config.mcpvault_bin = args.mcpvault_bin
        changed = True
    if changed:
        config.save()
        print("Config saved to ~/.config/second-brain/config.json (mode 600)")
    else:
        print(f"vault_path       : {config.vault_path or '(not set)'}")
        print(f"mcpvault_bin     : {config.mcpvault_bin}")
        print(f"graphify_out_dir : {config.graphify_out_dir}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="second-brain",
        description="Second Brain: connect Obsidian, research, and knowledge graphs",
    )
    parser.add_argument("-q", "--quiet", action="store_true", help="Suppress progress output")
    sub = parser.add_subparsers(dest="command", required=True)

    p_res = sub.add_parser("research", help="Research a topic and write notes to vault")
    p_res.add_argument("topic", nargs="+", help="Topic to research")

    sub.add_parser("graph", help="Build knowledge graph from vault")

    p_qry = sub.add_parser("query", help="Query the knowledge graph")
    p_qry.add_argument("question", nargs="+", help="Question to ask")

    p_srch = sub.add_parser("search", help="Full-text search across vault notes")
    p_srch.add_argument("query", nargs="+", help="Search query")

    p_cfg = sub.add_parser("config", help="View or set configuration")
    p_cfg.add_argument("--vault", help="Path to your Obsidian vault")
    p_cfg.add_argument("--mcpvault-bin", dest="mcpvault_bin", help="Path to mcpvault binary")

    args = parser.parse_args()
    config = Config.load()

    handlers = {
        "research": cmd_research,
        "graph": cmd_graph,
        "query": cmd_query,
        "search": cmd_search,
        "config": cmd_config,
    }
    sys.exit(handlers[args.command](args, config))
