"""Unit tests for agent tools and knowledge providers."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.knowledge.bedrock_provider import (
    BedrockKnowledgeProvider,
    KnowledgeRetrievalError,
)
from app.knowledge.local_provider import LocalKnowledgeProvider
from app.tool_tracking import start_tool_tracking
from app.tools.get_api_params import (
    extract_category,
    extract_product_id,
    get_api_params,
    is_safe_product_id,
)
from app.tools.kb_search import create_kb_search_tool
from app.tools.query_api import LOCAL_PRODUCT_CATALOG, create_query_api_tool
from app.tools.validate_answer import validate_answer


def _call(tool_fn, **kwargs):
    """Invoke a Strands @tool function, unwrapping if needed."""
    target = getattr(tool_fn, "__wrapped__", tool_fn)
    # Some Strands versions expose .tool_func / .func
    for attr in ("tool_func", "func", "callback", "__call__"):
        candidate = getattr(tool_fn, attr, None)
        if callable(candidate) and candidate is not tool_fn:
            try:
                return candidate(**kwargs)
            except TypeError:
                continue
    return target(**kwargs)


def test_local_knowledge_search_finds_abc() -> None:
    provider = LocalKnowledgeProvider()
    results = provider.search("price of product ABC-123")
    assert results
    assert any("ABC-123" in hit.text for hit in results)
    assert len(results) <= 5


def test_local_knowledge_search_empty_query() -> None:
    provider = LocalKnowledgeProvider()
    assert provider.search("   ") == []


def test_kb_search_tool() -> None:
    start_tool_tracking()
    tool = create_kb_search_tool(LocalKnowledgeProvider())
    result = _call(tool, query="XYZ-999 availability")
    assert result["query"] == "XYZ-999 availability"
    assert isinstance(result["results"], list)
    assert any("XYZ-999" in item["text"] for item in result["results"])


def test_product_id_validation() -> None:
    assert is_safe_product_id("ABC-123")
    assert is_safe_product_id("XYZ-999")
    assert is_safe_product_id("001")
    assert not is_safe_product_id("INVALID")
    assert not is_safe_product_id("../etc/passwd")
    assert not is_safe_product_id("abc-123")  # must be uppercase form
    assert extract_product_id("What is the price of product ABC-123?") == "ABC-123"
    assert extract_product_id("What is the price of product 001?") == "001"


def test_get_api_params_valid() -> None:
    start_tool_tracking()
    result = _call(get_api_params, user_query="price of ABC-123")
    assert result["valid"] is True
    assert result["endpoint"] == "/products/ABC-123"
    assert result["method"] == "GET"
    assert result["path_params"]["product_id"] == "ABC-123"


def test_get_api_params_accepts_dataset_product_id() -> None:
    start_tool_tracking()
    result = _call(get_api_params, user_query="price of 001")
    assert result["valid"] is True
    assert result["endpoint"] == "/products/001"


def test_get_api_params_resolves_category_filter() -> None:
    start_tool_tracking()
    result = _call(get_api_params, user_query="todos los productos de la categoria networking")
    assert extract_category("networking products") == "networking"
    assert result["valid"] is True
    assert result["endpoint"] == "/products"
    assert result["query_params"] == {"category": "networking"}


def test_query_api_local_dataset_product() -> None:
    start_tool_tracking()
    tool = create_query_api_tool(base_url="")
    result = _call(tool, endpoint="/products/001", method="GET")
    assert result["success"] is True
    assert result["data"]["name"] == "Wireless Mouse"
    assert result["data"]["product_id"] == "001"


def test_query_api_local_category_search() -> None:
    start_tool_tracking()
    tool = create_query_api_tool(base_url="")
    result = _call(tool, endpoint="/products", method="GET", query_params={"category": "networking"})
    assert result["success"] is True
    assert result["data"]["count"] == 4
    assert {item["product_id"] for item in result["data"]["products"]} == {"016", "017", "018", "019"}


def test_get_api_params_invalid_product() -> None:
    start_tool_tracking()
    result = _call(get_api_params, user_query="price of INVALID")
    assert result["valid"] is False
    assert "product_id" in result["missing_params"] or result.get("error")


def test_query_api_local_mock() -> None:
    start_tool_tracking()
    tool = create_query_api_tool(base_url="")
    result = _call(tool, endpoint="/products/ABC-123", method="GET")
    assert result["success"] is True
    assert result["status_code"] == 200
    assert result["data"]["name"] == "Mechanical Keyboard"
    assert result["data"]["price"] == LOCAL_PRODUCT_CATALOG["ABC-123"]["price"]


def test_query_api_rejects_ssrf() -> None:
    start_tool_tracking()
    tool = create_query_api_tool(base_url="")
    result = _call(tool, endpoint="https://evil.example/products/ABC-123", method="GET")
    assert result["success"] is False


def test_query_api_rejects_non_get() -> None:
    start_tool_tracking()
    tool = create_query_api_tool(base_url="")
    result = _call(tool, endpoint="/products/ABC-123", method="POST")
    assert result["success"] is False


def test_validate_answer_success() -> None:
    start_tool_tracking()
    api_result = LOCAL_PRODUCT_CATALOG["ABC-123"]
    result = _call(
        validate_answer,
        answer="Mechanical Keyboard costs USD 120 and is currently available.",
        api_result=api_result,
    )
    assert result["valid"] is True
    assert result["issues"] == []


def test_validate_answer_failure_wrong_price() -> None:
    start_tool_tracking()
    api_result = LOCAL_PRODUCT_CATALOG["ABC-123"]
    result = _call(
        validate_answer,
        answer="Mechanical Keyboard costs USD 999 and is currently available.",
        api_result=api_result,
    )
    assert result["valid"] is False
    assert result["issues"]
    assert "120" in result["validated_answer"]


def test_validate_answer_rejects_secrets() -> None:
    start_tool_tracking()
    result = _call(
        validate_answer,
        answer="Use key AKIAIOSFODNN7EXAMPLE to access the product.",
        api_result=LOCAL_PRODUCT_CATALOG["ABC-123"],
    )
    assert result["valid"] is False


def test_bedrock_provider_normalizes_results() -> None:
    client = MagicMock()
    client.retrieve.return_value = {
        "retrievalResults": [
            {
                "content": {"text": "Product ABC-123 docs"},
                "score": 0.91,
                "location": {"s3Location": {"uri": "s3://bucket/doc.md"}},
            },
            {"content": {"text": ""}, "score": 0.1},
            {"content": {}, "score": None, "location": None},
        ]
    }
    provider = BedrockKnowledgeProvider(
        knowledge_base_id="kb-123",
        region_name="us-east-1",
        client=client,
    )
    hits = provider.search("ABC-123")
    assert len(hits) == 1
    assert hits[0].text == "Product ABC-123 docs"
    assert hits[0].score == pytest.approx(0.91)
    assert hits[0].source == "s3://bucket/doc.md"


def test_bedrock_provider_sanitizes_errors() -> None:
    client = MagicMock()
    client.retrieve.side_effect = Exception("secret AKIAIOSFODNN7EXAMPLE boom")
    # Force ClientError-like path via wrapping — provider catches BotoCore/ClientError.
    from botocore.exceptions import ClientError

    client.retrieve.side_effect = ClientError(
        {"Error": {"Code": "AccessDenied", "Message": "denied"}},
        "Retrieve",
    )
    provider = BedrockKnowledgeProvider(
        knowledge_base_id="kb-123",
        region_name="us-east-1",
        client=client,
    )
    with pytest.raises(KnowledgeRetrievalError) as exc_info:
        provider.search("query")
    assert "AKIA" not in str(exc_info.value)
