"""Obsidian vault interface via mcpvault MCP server subprocess.

Security notes:
- mcpvault is launched with an explicit list of arguments (no shell=True)
  to prevent command injection.
- Every path written to the vault is validated to remain inside the vault
  root before the MCP call is made (path-traversal guard).
- The subprocess communicates over stdio only; no network port is opened.
"""
import json
from pathlib import Path
from typing import Any

from .config import Config
from .security import validate_vault_path


class VaultError(Exception):
    pass


class VaultClient:
    """JSON-RPC-over-stdio client for a mcpvault subprocess.

    Use as a context manager::

        with VaultClient(config) as vault:
            vault.write_note("folder/note.md", content)
    """

    def __init__(self, config: Config) -> None:
        self._config = config
        self._proc = None
        self._msg_id = 0

    def __enter__(self) -> "VaultClient":
        import subprocess

        vault_str = str(self._config.vault)
        # List form — never shell=True — prevents command injection
        self._proc = subprocess.Popen(
            [self._config.mcpvault_bin, vault_str],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self._initialize()
        return self

    def __exit__(self, *_) -> None:
        if self._proc is None:
            return
        try:
            self._proc.stdin.close()
            self._proc.wait(timeout=5)
        except Exception:
            self._proc.kill()
        finally:
            self._proc = None

    # ------------------------------------------------------------------ internal
    def _send(self, method: str, params: dict) -> Any:
        self._msg_id += 1
        payload = json.dumps(
            {"jsonrpc": "2.0", "id": self._msg_id, "method": method, "params": params}
        )
        self._proc.stdin.write(payload + "\n")
        self._proc.stdin.flush()
        raw = self._proc.stdout.readline()
        if not raw:
            stderr = self._proc.stderr.read(2000)
            raise VaultError(f"mcpvault process exited unexpectedly: {stderr}")
        resp = json.loads(raw)
        if "error" in resp:
            raise VaultError(f"mcpvault error: {resp['error'].get('message', resp['error'])}")
        return resp.get("result")

    def _tool(self, name: str, arguments: dict) -> Any:
        return self._send("tools/call", {"name": name, "arguments": arguments})

    def _initialize(self) -> None:
        self._send(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "second-brain", "version": "0.1.0"},
            },
        )

    # ------------------------------------------------------------------ public API
    def write_note(self, relative_path: str, content: str, mode: str = "rewrite") -> None:
        """Write a note. Raises ValueError if path escapes the vault root."""
        validate_vault_path(self._config.vault, self._config.vault / relative_path)
        self._tool("write_note", {"path": relative_path, "content": content, "mode": mode})

    def read_note(self, relative_path: str) -> str:
        """Read a note. Raises ValueError if path escapes the vault root."""
        validate_vault_path(self._config.vault, self._config.vault / relative_path)
        result = self._tool("read_note", {"path": relative_path})
        return result.get("content", "") if result else ""

    def search(self, query: str, limit: int = 10) -> list[dict]:
        result = self._tool("search_notes", {"query": query, "limit": limit})
        return result.get("results", []) if result else []

    def list_dir(self, path: str = "") -> list[dict]:
        result = self._tool("list_directory", {"path": path})
        return result.get("entries", []) if result else []

    def note_exists(self, relative_path: str) -> bool:
        try:
            self.read_note(relative_path)
            return True
        except VaultError:
            return False
