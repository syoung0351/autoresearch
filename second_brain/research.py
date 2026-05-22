"""Research pipeline: topic → structured knowledge via Claude API.

Uses prompt caching on the system prompt to reduce cost on repeated calls.
All API communication happens over HTTPS to Anthropic's servers; no
custom network config or proxies are added.
"""
from dataclasses import dataclass, field

import anthropic

from .config import Config
from .security import validate_topic

# System prompt is cached (ephemeral) — charged once per cache TTL (~5 min)
_SYSTEM_PROMPT = (
    "You are a knowledge architect building a second brain in Obsidian. "
    "Given a research topic, extract structured knowledge: key concepts, "
    "their definitions, relationships between them, subtopics worth exploring, "
    "and open questions. Output clean, factual, encyclopedic information. "
    "Never include API keys, passwords, personal data, or sensitive information "
    "in any field. Keep definitions concise (1-3 sentences)."
)

_EXTRACT_TOOL = {
    "name": "extract_knowledge",
    "description": "Extract structured knowledge from a research topic for an Obsidian vault",
    "input_schema": {
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "Canonical title for the hub note (title-case, no special chars)",
            },
            "summary": {
                "type": "string",
                "description": "2-3 sentence plain-English overview of the topic",
            },
            "concepts": {
                "type": "array",
                "description": "Key concepts that make up this topic",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "definition": {"type": "string"},
                        "connections": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Names of other concepts this one links to",
                        },
                    },
                    "required": ["name", "definition", "connections"],
                },
            },
            "subtopics": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Subtopics worth researching next",
            },
            "open_questions": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Interesting open questions this topic raises",
            },
            "tags": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Lowercase Obsidian tags (no # prefix, no spaces)",
            },
        },
        "required": ["title", "summary", "concepts", "subtopics", "open_questions", "tags"],
    },
}


@dataclass
class ResearchResult:
    title: str
    summary: str
    concepts: list[dict] = field(default_factory=list)
    subtopics: list[str] = field(default_factory=list)
    open_questions: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)


def research_topic(topic: str, config: Config) -> ResearchResult:
    """Call Claude to extract structured knowledge for a topic.

    Prompt caching is enabled on the system prompt, so repeated calls
    within the cache TTL cost ~10% of the input token price.
    """
    topic = validate_topic(topic)
    # API key is read from env here — never logged or stored
    client = anthropic.Anthropic(api_key=config.anthropic_api_key)

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=4096,
        system=[
            {
                "type": "text",
                "text": _SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        tools=[_EXTRACT_TOOL],
        tool_choice={"type": "tool", "name": "extract_knowledge"},
        messages=[
            {
                "role": "user",
                "content": (
                    f"Research this topic for my Obsidian second brain:\n\n"
                    f"**Topic:** {topic}\n\n"
                    f"Extract up to {config.max_concepts_per_topic} key concepts. "
                    f"Each concept should have a clear definition and list which "
                    f"other concepts it connects to."
                ),
            }
        ],
    )

    for block in response.content:
        if block.type == "tool_use" and block.name == "extract_knowledge":
            d = block.input
            return ResearchResult(
                title=d["title"],
                summary=d["summary"],
                concepts=d.get("concepts", []),
                subtopics=d.get("subtopics", []),
                open_questions=d.get("open_questions", []),
                tags=d.get("tags", []),
            )

    raise RuntimeError(
        "Claude did not return structured knowledge. "
        "Check ANTHROPIC_API_KEY and your account quota."
    )
