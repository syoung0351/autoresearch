"""Input validation and path-traversal prevention."""
import re
from pathlib import Path

_MAX_TOPIC_LEN = 200
_MAX_QUERY_LEN = 500
# Filenames: allow word chars, spaces, hyphens, dots — nothing else
_SAFE_CHARS = re.compile(r'[^\w\s\-]')


def validate_topic(topic: str) -> str:
    """Validate and return a stripped topic string."""
    topic = topic.strip()
    if not topic:
        raise ValueError("Topic cannot be empty")
    if len(topic) > _MAX_TOPIC_LEN:
        raise ValueError(f"Topic too long (max {_MAX_TOPIC_LEN} chars)")
    return topic


def validate_query(query: str) -> str:
    """Validate and return a stripped query string."""
    query = query.strip()
    if not query:
        raise ValueError("Query cannot be empty")
    if len(query) > _MAX_QUERY_LEN:
        raise ValueError(f"Query too long (max {_MAX_QUERY_LEN} chars)")
    return query


def safe_filename(name: str) -> str:
    """Convert a title/concept name to a safe filename fragment.

    Strips characters that could cause path injection or filesystem issues.
    """
    name = _SAFE_CHARS.sub('', name)
    name = re.sub(r'\s+', ' ', name).strip()
    return name[:100] or "untitled"


def validate_vault_path(vault_root: Path, target: Path) -> Path:
    """Raise ValueError if target is outside vault_root (path traversal guard)."""
    try:
        target.resolve().relative_to(vault_root.resolve())
    except ValueError:
        raise ValueError(
            f"Security: path '{target}' escapes vault root '{vault_root}'"
        )
    return target.resolve()
