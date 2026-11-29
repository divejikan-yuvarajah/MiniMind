"""Read-only access to the fixed fictional catalog."""

import json
from pathlib import Path
from pydantic import TypeAdapter, ValidationError
from core.exceptions import ToolError
from tools.schemas import KnowledgeSearchInput, Product

DATASET_PATH = Path(__file__).resolve().parents[1] / "data" / "products.json"


def search_knowledge(arguments: KnowledgeSearchInput) -> dict:
    try:
        products = TypeAdapter(list[Product]).validate_python(json.loads(DATASET_PATH.read_text(encoding="utf-8")))
        if len({product.id for product in products}) != len(products):
            raise ValueError("duplicate IDs")
    except FileNotFoundError:
        raise ToolError("DATASET_NOT_FOUND", "The local catalog is missing.") from None
    except (OSError, ValueError, ValidationError):
        raise ToolError("INVALID_DATASET", "The local catalog could not be validated.") from None
    query = arguments.query.strip().casefold()
    category = arguments.category.strip().casefold()
    matched = [product for product in products if
        (not query or query in " ".join((product.id, product.name, product.category)).casefold())
        and (not category or category == product.category.casefold())
        and (arguments.min_price is None or product.price_lkr >= arguments.min_price)
        and (arguments.max_price is None or product.price_lkr <= arguments.max_price)
        and (not arguments.in_stock_only or product.stock > 0)]
    matched.sort(key=lambda product: product.id)
    matched.sort(key=lambda product: getattr(product, arguments.sort_by).casefold() if arguments.sort_by == "name" else getattr(product, arguments.sort_by), reverse=arguments.sort_order == "desc")
    returned = matched[:arguments.limit]
    return {"products": [product.model_dump() for product in returned], "count": len(returned),
            "matched_count": len(matched), "returned_count": len(returned),
            "source": "data/products.json", "fictional": True, "currency": "LKR", "dataset_version": "1.0.0"}
