"""Obsidian note templates using Obsidian Flavored Markdown.

Uses wikilinks [[like this]], callouts, YAML frontmatter properties,
and inline tags — all idiomatic Obsidian syntax per obsidian-skills.
"""
import datetime

from .research import ResearchResult
from .security import safe_filename


def _today() -> str:
    return datetime.date.today().isoformat()


def hub_note(result: ResearchResult) -> str:
    """Create a hub note that links out to all concept notes."""
    tags_yaml = "\n".join(f"  - {t}" for t in result.tags)
    concept_links = "\n".join(
        f"- [[{safe_filename(c['name'])}]]" for c in result.concepts
    )
    subtopic_links = "\n".join(
        f"- [[{safe_filename(s)}]]" for s in result.subtopics
    )
    questions = "\n".join(f"- {q}" for q in result.open_questions)

    return f"""---
title: "{result.title}"
created: {_today()}
type: hub
tags:
{tags_yaml}
---

# {result.title}

> [!abstract] Overview
> {result.summary}

## Key Concepts
{concept_links}

## Subtopics to Explore
{subtopic_links}

## Open Questions
{questions}
"""


def concept_note(concept: dict, parent_title: str) -> str:
    """Create a leaf note for a single concept."""
    connections = "\n".join(
        f"- [[{safe_filename(c)}]]" for c in concept.get("connections", [])
    )
    parent_link = safe_filename(parent_title)

    return f"""---
title: "{concept['name']}"
created: {_today()}
type: concept
parent: "[[{parent_link}]]"
---

# {concept['name']}

{concept['definition']}

## Connects To
{connections}

## Part Of
- [[{parent_link}]]
"""


def graph_report_note(report_md: str, vault_name: str) -> str:
    """Wrap a graphify GRAPH_REPORT.md as an Obsidian note."""
    return f"""---
title: "Knowledge Graph Report"
created: {_today()}
type: graph-report
---

# Knowledge Graph — {vault_name}

> [!info] Auto-generated
> Built by graphify. Re-run `second-brain graph` to refresh.

{report_md}
"""
