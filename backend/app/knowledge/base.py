"""Knowledge provider interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class KnowledgeHit:
    """A single knowledge retrieval result."""

    text: str
    score: float
    source: str


class KnowledgeProvider(ABC):
    """Abstract interface for knowledge retrieval backends."""

    @abstractmethod
    def search(self, query: str, *, top_k: int = 5) -> list[KnowledgeHit]:
        """Return up to ``top_k`` relevant documents for ``query``."""
