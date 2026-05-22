"""Configuration management.

All secrets (API keys) come exclusively from environment variables.
The config file stores only non-sensitive settings and is written
with mode 600 (owner read/write only).
"""
import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "second-brain"
CONFIG_FILE = CONFIG_DIR / "config.json"

_ALLOWED_KEYS = {"vault_path", "mcpvault_bin", "graphify_out_dir", "max_concepts_per_topic"}


@dataclass
class Config:
    vault_path: str = ""
    mcpvault_bin: str = "mcpvault"
    graphify_out_dir: str = "graphify-out"
    max_concepts_per_topic: int = 8

    # ------------------------------------------------------------------ secrets
    @property
    def anthropic_api_key(self) -> str:
        """Read ANTHROPIC_API_KEY from environment — never stored on disk."""
        key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not key:
            raise EnvironmentError(
                "ANTHROPIC_API_KEY environment variable is not set.\n"
                "Export it before running: export ANTHROPIC_API_KEY=sk-ant-..."
            )
        return key

    # ------------------------------------------------------------------ vault
    @property
    def vault(self) -> Path:
        """Resolve and validate the Obsidian vault path."""
        if not self.vault_path:
            raise ValueError(
                "Vault path not configured.\n"
                "Run: second-brain config --vault /path/to/your/vault"
            )
        p = Path(self.vault_path).expanduser().resolve()
        if not p.is_dir():
            raise ValueError(f"Vault path is not a directory: {p}")
        return p

    # ------------------------------------------------------------------ persistence
    def save(self) -> None:
        """Write config to disk with mode 600 (no group/world read)."""
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        data = {
            "vault_path": self.vault_path,
            "mcpvault_bin": self.mcpvault_bin,
            "graphify_out_dir": self.graphify_out_dir,
            "max_concepts_per_topic": self.max_concepts_per_topic,
        }
        CONFIG_FILE.write_text(json.dumps(data, indent=2))
        # Restrict to owner read/write only — no group or world access
        CONFIG_FILE.chmod(stat.S_IRUSR | stat.S_IWUSR)

    @classmethod
    def load(cls) -> "Config":
        """Load config from disk, ignoring unknown keys (safe deserialization)."""
        if not CONFIG_FILE.exists():
            return cls()
        try:
            raw = json.loads(CONFIG_FILE.read_text())
            # Whitelist-only: drop any keys not in _ALLOWED_KEYS
            safe = {k: v for k, v in raw.items() if k in _ALLOWED_KEYS}
            return cls(**safe)
        except (json.JSONDecodeError, TypeError):
            return cls()
