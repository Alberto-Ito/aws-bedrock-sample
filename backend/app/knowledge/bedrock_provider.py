"""Amazon Bedrock Knowledge Bases retrieval provider."""

from __future__ import annotations

import logging
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.knowledge.base import KnowledgeHit, KnowledgeProvider

logger = logging.getLogger(__name__)


class KnowledgeRetrievalError(RuntimeError):
    """Sanitized error raised when Bedrock retrieval fails."""


class BedrockKnowledgeProvider(KnowledgeProvider):
    """Retrieve documents from an Amazon Bedrock Knowledge Base."""

    def __init__(
        self,
        *,
        knowledge_base_id: str,
        region_name: str,
        client: Any | None = None,
    ) -> None:
        if not knowledge_base_id:
            raise ValueError("knowledge_base_id is required for BedrockKnowledgeProvider")
        self._knowledge_base_id = knowledge_base_id
        self._client = client or boto3.client(
            "bedrock-agent-runtime",
            region_name=region_name,
        )

    def search(self, query: str, *, top_k: int = 5) -> list[KnowledgeHit]:
        try:
            response = self._client.retrieve(
                knowledgeBaseId=self._knowledge_base_id,
                retrievalQuery={"text": query},
                retrievalConfiguration={
                    "vectorSearchConfiguration": {
                        "numberOfResults": max(1, min(top_k, 5)),
                    }
                },
            )
        except (ClientError, BotoCoreError) as exc:
            logger.exception("Bedrock Knowledge Base retrieve failed")
            raise KnowledgeRetrievalError(
                "Unable to retrieve knowledge base results at this time."
            ) from exc

        results: list[KnowledgeHit] = []
        for item in response.get("retrievalResults", []) or []:
            content = item.get("content") or {}
            text = (content.get("text") or "").strip()
            if not text:
                continue
            score_raw = item.get("score")
            try:
                score = float(score_raw) if score_raw is not None else 0.0
            except (TypeError, ValueError):
                score = 0.0
            source = self._extract_source(item.get("location"))
            results.append(KnowledgeHit(text=text, score=score, source=source))
        return results

    @staticmethod
    def _extract_source(location: dict[str, Any] | None) -> str:
        if not location or not isinstance(location, dict):
            return "bedrock-kb"
        for key in ("s3Location", "webLocation", "confluenceLocation", "salesforceLocation"):
            nested = location.get(key)
            if isinstance(nested, dict):
                uri = nested.get("uri") or nested.get("url")
                if uri:
                    return str(uri)
        loc_type = location.get("type")
        return str(loc_type) if loc_type else "bedrock-kb"
