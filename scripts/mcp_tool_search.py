"""BM25 retrieval for progressive MCP tool discovery.

Only the compact catalog is searched. Full JSON schemas are returned one at a time
by describe_tool(), keeping large MCP installations out of the model prompt.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

TOKEN_RE = re.compile(r"[A-Za-z0-9]+")
MAX_QUERY_TERMS = 16
MAX_RESULTS = 8
DEFAULT_DEFERRAL_THRESHOLD = 16


def should_defer(tool_defs: list[dict], threshold: int = DEFAULT_DEFERRAL_THRESHOLD) -> bool:
    """Use progressive discovery only when the eager schema catalog is large."""
    return len(tool_defs) >= max(1, int(threshold))


def _stem(token: str) -> str:
    """Small dependency-free English normalizer for tool names/descriptions."""
    if len(token) > 5 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 6 and token.endswith("ing"):
        return token[:-3]
    if len(token) > 5 and token.endswith("ed"):
        return token[:-2]
    if len(token) > 4 and token.endswith("es"):
        return token[:-2]
    if len(token) > 3 and token.endswith("s"):
        return token[:-1]
    return token


def tokenize(text: str) -> list[str]:
    return [_stem(m.group(0).lower()) for m in TOKEN_RE.finditer(text or "")]


def _function(tool_def: dict) -> dict:
    value = tool_def.get("function") if isinstance(tool_def, dict) else None
    return value if isinstance(value, dict) else {}


@dataclass(frozen=True)
class CatalogEntry:
    name: str
    description: str
    schema: dict
    tokens: tuple[str, ...]


def build_catalog(tool_defs: list[dict]) -> list[CatalogEntry]:
    """Index name, owning server, description and top-level argument names."""
    entries = []
    for definition in tool_defs:
        fn = _function(definition)
        name = fn.get("name")
        if not isinstance(name, str) or not name:
            continue
        description = fn.get("description") if isinstance(fn.get("description"), str) else ""
        parameters = fn.get("parameters") if isinstance(fn.get("parameters"), dict) else {}
        properties = parameters.get("properties") if isinstance(parameters.get("properties"), dict) else {}
        # Include the original server label so a query like "github" can reach tools
        # whose function names don't repeat the service name.
        server, separator, local_name = name.partition("__")
        search_name = f"{server} {local_name if separator else name}".replace("_", " ").replace("-", " ")
        arg_names = " ".join(str(key).replace("_", " ").replace("-", " ") for key in properties)
        tokens = tuple(tokenize(f"{search_name} {description} {arg_names}"))
        entries.append(CatalogEntry(name, description[:1024], definition, tokens))
    return entries


def _bm25(query: list[str], doc: tuple[str, ...], df: Counter, n_docs: int, avg_dl: float,
          k1: float = 1.5, b: float = 0.75) -> float:
    tf = Counter(doc)
    score = 0.0
    length = len(doc)
    for term in query:
        freq = tf.get(term, 0)
        if not freq:
            continue
        n = df.get(term, 0)
        inverse = math.log(1.0 + (n_docs - n + 0.5) / (n + 0.5))
        denom = freq + k1 * (1.0 - b + b * length / max(avg_dl, 1.0))
        score += inverse * (freq * (k1 + 1.0)) / denom
    return score


def search_catalog(catalog: list[CatalogEntry], query: str, limit: int = 5) -> list[dict]:
    """Return a compact, relevance-ranked shortlist using rare-term admission gates."""
    query_text = " ".join(TOKEN_RE.findall(str(query or "").lower()))
    query_terms = list(dict.fromkeys(tokenize(query_text)))[:MAX_QUERY_TERMS]
    if not catalog or not query_terms:
        return []
    try:
        limit = max(1, min(int(limit), MAX_RESULTS))
    except (TypeError, ValueError):
        limit = 5
    n_docs = len(catalog)
    df = Counter(term for entry in catalog for term in set(entry.tokens))
    answerable = {term for term in query_terms if df.get(term, 0)}
    if not answerable:
        return []
    rarest = min(answerable, key=lambda term: (df[term], term))
    required = 1 if len(answerable) <= 2 else math.ceil(len(answerable) * 0.5)
    exact = " ".join(tokenize(query_text))
    average_length = sum(len(entry.tokens) for entry in catalog) / n_docs
    scored = []
    for entry in catalog:
        terms = set(entry.tokens)
        coverage = sum(term in terms for term in answerable)
        exact_name = " ".join(tokenize(entry.name.replace("__", " "))) == exact
        if not exact_name and (rarest not in terms or coverage < required):
            continue
        score = float("inf") if exact_name else _bm25(query_terms, entry.tokens, df, n_docs, average_length)
        scored.append((score, entry))
    scored.sort(key=lambda item: (-item[0], item[1].name))
    return [{"name": entry.name, "description": entry.description[:420]}
            for _score, entry in scored[:limit]]


def describe_tool(catalog: list[CatalogEntry], name: str) -> dict | None:
    """Return one exact schema; never fuzzy-resolve a name supplied by the model."""
    if not isinstance(name, str):
        return None
    for entry in catalog:
        if entry.name == name:
            fn = _function(entry.schema)
            return {
                "name": entry.name,
                "description": entry.description,
                "parameters": fn.get("parameters") or {"type": "object", "properties": {}},
            }
    return None


BRIDGE_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "oc_tool_search",
            "description": "Search the connected MCP tool catalog by task, service, capability or argument name. Use this first when you need a tool; then call oc_tool_describe with an exact returned name before calling it.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "What you need to do, e.g. create a GitHub issue or search a file."},
                    "limit": {"type": "integer", "minimum": 1, "maximum": MAX_RESULTS, "default": 5},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "oc_tool_describe",
            "description": "Return the full schema for one exact MCP tool name returned by oc_tool_search. Do this before oc_tool_call; do not guess argument names.",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string", "description": "Exact name returned by oc_tool_search."}},
                "required": ["name"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "oc_tool_call",
            "description": "Invoke one MCP tool that you previously described with oc_tool_describe. Pass its exact name and arguments conforming to the returned schema. The underlying tool still requires its normal approval and permission checks.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Exact MCP tool name previously described."},
                    "arguments": {"type": "object", "description": "Arguments matching that tool schema."},
                },
                "required": ["name", "arguments"],
                "additionalProperties": False,
            },
        },
    },
]

BRIDGE_NAMES = frozenset(item["function"]["name"] for item in BRIDGE_TOOLS)
