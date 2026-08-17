"""get_api_params tool — derive safe, allowlisted API call parameters."""

from __future__ import annotations

import re
from typing import Any

from strands import tool

from app.models import ApiParamsResponse
from app.products import PRODUCTS
from app.tool_tracking import record_tool

# Safe IDs are legacy codes (ABC-123) or three-digit catalog IDs (001).
PRODUCT_ID_PATTERN = re.compile(r"(?:^[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+$|^\d{3}$)")

ALLOWED_PRODUCTS = frozenset({"ABC-123", "XYZ-999", *[f"{item:03d}" for item in range(1, 101)]})
ENDPOINT_TEMPLATE = "/products/{product_id}"
COLLECTION_ENDPOINT = "/products"
ALLOWED_CATEGORIES = frozenset(
    str(product["category"]).lower() for product in PRODUCTS.values()
)


def extract_product_id(text: str) -> str | None:
    """Extract the first safe product ID from free text, if any."""
    candidates = re.findall(
        r"\b(?:[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+|\d{3})\b",
        text.upper(),
    )
    for candidate in candidates:
        if PRODUCT_ID_PATTERN.fullmatch(candidate):
            return candidate
    return None


def is_safe_product_id(product_id: str) -> bool:
    """Return True when ``product_id`` matches the allowlist pattern."""
    return bool(PRODUCT_ID_PATTERN.fullmatch(product_id))


def extract_category(text: str) -> str | None:
    """Extract a known catalog category from free text."""
    normalized = (text or "").lower()
    for category in ALLOWED_CATEGORIES:
        if re.search(rf"\b{re.escape(category)}\b", normalized):
            return category
    return None


@tool
def get_api_params(
    user_query: str,
    product_id: str | None = None,
    category: str | None = None,
    name: str | None = None,
    available: bool | None = None,
) -> dict[str, Any]:
    """Determine validated parameters for the product API.

    Never invent parameters. Product detail requests use GET /products/{product_id}.
    Catalog searches use GET /products with optional category, name, and available
    filters. Categories must be from the local catalog allowlist.

    Args:
        user_query: The original user question, used to extract a product ID.
        product_id: Optional explicit product ID override.
        category: Optional product category filter, such as ``networking``.
        name: Optional product-name search filter.
        available: Optional availability filter.

    Returns:
        A dict describing whether the request is valid and which parameters to use.
    """
    resolved = (product_id or "").strip().upper() or None
    if not resolved:
        resolved = extract_product_id(user_query or "")

    resolved_category = (category or "").strip().lower() or extract_category(user_query)
    resolved_name = (name or "").strip() or None

    # A filter request deliberately has no product ID. It is a collection query.
    if resolved_category or resolved_name or available is not None:
        if resolved_category and resolved_category not in ALLOWED_CATEGORIES:
            record_tool("get_api_params", "error", "Unknown category filter")
            return ApiParamsResponse(
                valid=False,
                missing_params=[],
                error=f"Unknown category: {resolved_category}",
            ).model_dump()
        query_params: dict[str, str] = {}
        if resolved_category:
            query_params["category"] = resolved_category
        if resolved_name:
            query_params["name"] = resolved_name
        if available is not None:
            query_params["available"] = str(available).lower()
        record_tool("get_api_params", "success", "Resolved catalog search")
        return ApiParamsResponse(
            valid=True,
            endpoint=COLLECTION_ENDPOINT,
            method="GET",
            query_params=query_params,
            missing_params=[],
        ).model_dump()

    if not resolved:
        record_tool("get_api_params", "error", "Missing parameters: product_id")
        return ApiParamsResponse(
            valid=False,
            missing_params=["product_id"],
            error="No product_id found in the request",
        ).model_dump()

    if not is_safe_product_id(resolved):
        record_tool("get_api_params", "error", "product_id failed safety validation")
        return ApiParamsResponse(
            valid=False,
            missing_params=["product_id"],
            error="product_id failed safety validation",
        ).model_dump()

    if resolved not in ALLOWED_PRODUCTS:
        record_tool("get_api_params", "error", f"Unknown product_id: {resolved}")
        return ApiParamsResponse(
            valid=False,
            path_params={"product_id": resolved},
            missing_params=[],
            error=f"Unknown product_id: {resolved}",
        ).model_dump()

    endpoint = ENDPOINT_TEMPLATE.format(product_id=resolved)
    record_tool("get_api_params", "success", f"Resolved endpoint {endpoint}")
    return ApiParamsResponse(
        valid=True,
        endpoint=endpoint,
        method="GET",
        path_params={"product_id": resolved},
        query_params={},
        missing_params=[],
    ).model_dump()
