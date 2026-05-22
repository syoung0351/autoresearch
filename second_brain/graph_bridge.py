"""Interface to graphify: invoke as a subprocess and parse its outputs.

Security notes:
- All subprocess calls use list args (no shell=True) to prevent injection.
- Output directory is validated to remain inside the vault root.
- stderr is captured and truncated before surfacing in error messages
  to avoid leaking unexpected path or env information.
"""
import shutil
import subprocess
from pathlib import Path

from .config import Config
from .security import validate_vault_path

_STDERR_MAX = 2000  # chars of stderr to include in errors


class GraphifyError(Exception):
    pass


def _graphify_cmd() -> list[str]:
    """Return the command prefix to invoke graphify."""
    if shutil.which("graphify"):
        return ["graphify"]
    # Fallback: python -m graphify
    result = subprocess.run(
        ["python", "-m", "graphify", "--version"],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        return ["python", "-m", "graphify"]
    raise GraphifyError(
        "graphify is not installed. Install it with:\n  pip install graphifyy"
    )


def build_graph(config: Config) -> Path:
    """Run graphify on the vault and return the path to graph.json."""
    vault = config.vault
    out_dir = vault / config.graphify_out_dir
    # Ensure output stays inside the vault
    validate_vault_path(vault, out_dir)
    out_dir.mkdir(exist_ok=True)

    cmd = _graphify_cmd() + [
        str(vault),
        "--output", str(out_dir),
        "--format", "json",
    ]
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=300,
    )
    if result.returncode != 0:
        raise GraphifyError(
            f"graphify exited with code {result.returncode}:\n"
            f"{result.stderr[-_STDERR_MAX:]}"
        )

    graph_json = out_dir / "graph.json"
    if not graph_json.exists():
        raise GraphifyError(
            f"graphify ran successfully but produced no graph.json in {out_dir}"
        )
    return graph_json


def load_report(config: Config) -> str:
    """Read GRAPH_REPORT.md from graphify output dir, or return empty string."""
    report = config.vault / config.graphify_out_dir / "GRAPH_REPORT.md"
    if report.exists():
        return report.read_text(encoding="utf-8")
    return ""


def query_graph(config: Config, question: str) -> str:
    """Query an existing graph.json via graphify's query subcommand."""
    graph_json = config.vault / config.graphify_out_dir / "graph.json"
    if not graph_json.exists():
        raise GraphifyError(
            "No graph found. Build it first with: second-brain graph"
        )

    cmd = _graphify_cmd() + ["query", str(graph_json), question]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise GraphifyError(
            f"Query failed:\n{result.stderr[-_STDERR_MAX:]}"
        )
    return result.stdout.strip()
