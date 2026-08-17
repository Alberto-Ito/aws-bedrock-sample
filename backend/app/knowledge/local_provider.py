"""Local keyword-based knowledge provider for offline development."""

from __future__ import annotations

import json
import re
from pathlib import Path

from app.knowledge.base import KnowledgeHit, KnowledgeProvider

_DOCUMENTS_PATH = Path(__file__).with_name("sample_documents.json")


class LocalKnowledgeProvider(KnowledgeProvider):
    """Deterministic keyword search over bundled sample documents."""

    def __init__(self, documents_path: Path | None = None) -> None:
        path = documents_path or _DOCUMENTS_PATH
        with path.open(encoding="utf-8") as handle:
            raw = json.load(handle)
        self._documents: list[dict[str, str]] = raw

    def search(self, query: str, *, top_k: int = 5) -> list[KnowledgeHit]:
        tokens = self._tokenize(query)
        if not tokens:
            return []

        scored: list[KnowledgeHit] = []
        for document in self._documents:
            text = document.get("text", "")
            source = document.get("source", "local")
            doc_tokens = set(self._tokenize(text))
            overlap = tokens & doc_tokens
            if not overlap:
                continue
            score = len(overlap) / max(len(tokens), 1)
            # Boost exact product-id matches
            for token in tokens:
                if re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)+", token) and token in text:
                    score += 0.5
            scored.append(KnowledgeHit(text=text, score=round(min(score, 1.0), 4), source=source))

        scored.sort(key=lambda hit: hit.score, reverse=True)
        return scored[: max(1, min(top_k, 5))]

    @staticmethod
    def _tokenize(text: str) -> set[str]:
        return {token.upper() for token in re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", text)}
