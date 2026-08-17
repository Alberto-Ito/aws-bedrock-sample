#!/usr/bin/env python3
"""CDK app entrypoint for the Strands Chat MVP."""

from __future__ import annotations

import os

import aws_cdk as cdk

from stacks.strands_chat_stack import StrandsChatStack


def _require(value: str | None, name: str) -> str:
    if not value or not value.strip():
        raise ValueError(
            f"Missing required CDK context/env value: {name}. "
            f"Pass -c {name}=... or set the matching environment variable."
        )
    return value.strip()


app = cdk.App()

bedrock_model_id = _require(
    app.node.try_get_context("bedrockModelId") or os.getenv("BEDROCK_MODEL_ID"),
    "bedrockModelId",
)
knowledge_provider = (
    app.node.try_get_context("knowledgeProvider")
    or os.getenv("KNOWLEDGE_PROVIDER")
    or "local"
).strip().lower()
bedrock_kb_id = (
    app.node.try_get_context("bedrockKnowledgeBaseId")
    or os.getenv("BEDROCK_KNOWLEDGE_BASE_ID")
    or ""
).strip()
allowed_origins = (
    app.node.try_get_context("allowedOrigins")
    or os.getenv("ALLOWED_ORIGINS")
    or ""
).strip()

if knowledge_provider not in {"local", "bedrock"}:
    raise ValueError("knowledgeProvider must be 'local' or 'bedrock'")
if knowledge_provider == "bedrock" and not bedrock_kb_id:
    raise ValueError(
        "bedrockKnowledgeBaseId is required when knowledgeProvider=bedrock"
    )

StrandsChatStack(
    app,
    "StrandsChatStack",
    bedrock_model_id=bedrock_model_id,
    knowledge_provider=knowledge_provider,
    bedrock_knowledge_base_id=bedrock_kb_id or None,
    allowed_origins=allowed_origins,
    env=cdk.Environment(
        account=os.getenv("CDK_DEFAULT_ACCOUNT"),
        region=os.getenv("CDK_DEFAULT_REGION") or os.getenv("AWS_REGION") or "us-east-1",
    ),
)

app.synth()
