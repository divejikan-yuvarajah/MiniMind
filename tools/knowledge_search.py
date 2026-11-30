"""Read-only access to the fixed fictional catalog."""

import json
import unicodedata
from pathlib import Path
from pydantic import TypeAdapter, ValidationError
from core.exceptions import ToolError
from tools.schemas import KnowledgeSearchInput, Product

DATASET_PATH = Path(__file__).resolve().parents[1] / "data" / "products.json"


def load_catalog() -> list[Product]:
    try:
        with DATASET_PATH.open(encoding="utf-8") as file:
            payload = file.read(128001)
        if len(payload) > 128000:
            raise ValueError("catalog size")
        products = TypeAdapter(list[Product]).validate_python(json.loads(payload))
        if not 1 <= len(products) <= 1000:
            raise ValueError("catalog size")
        if len({normalize(product.id) for product in products}) != len(products):
            raise ValueError("duplicate IDs")
    except FileNotFoundError:
        raise ToolError("DATASET_NOT_FOUND", "The local catalog is missing.") from None
    except (OSError, ValueError, ValidationError):
        raise ToolError("INVALID_DATASET", "The local catalog could not be validated.") from None
    return products


def normalize(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


SOURCE = {"source": "data/products.json", "fictional": True, "currency": "LKR", "dataset_version": "1.0.0"}


def search_knowledge(arguments: KnowledgeSearchInput, catalog=None) -> dict:
    products = load_catalog() if catalog is None else catalog
    query = normalize(arguments.query)
    category = normalize(arguments.category)
    categories = set(map(normalize, arguments.categories))
    ids = set(map(normalize, arguments.product_ids))

    def matches(product):
        fields = list(map(normalize, (product.id, product.name, product.category)))
        if not query:
            return True
        if arguments.match == "exact":
            return query in fields
        text = " ".join(fields)
        if arguments.match == "keywords":
            return all(word in text for word in query.split())
        return query in text

    matched = [product for product in products if
        matches(product)
        and (not category or category == normalize(product.category))
        and (not categories or normalize(product.category) in categories)
        and (not ids or normalize(product.id) in ids)
        and (arguments.min_price is None or product.price_lkr >= arguments.min_price)
        and (arguments.max_price is None or product.price_lkr <= arguments.max_price)
        and (not arguments.in_stock_only or product.stock > 0)]
    matched.sort(key=lambda product: product.id)
    matched.sort(key=lambda product: getattr(product, arguments.sort_by).casefold() if arguments.sort_by == "name" else getattr(product, arguments.sort_by), reverse=arguments.sort_order == "desc")
    returned = matched[arguments.offset:arguments.offset + arguments.limit]
    end = arguments.offset + len(returned)
    fields = set(arguments.fields) if arguments.fields else None
    return {"products": [product.model_dump(include=fields) for product in returned], "count": len(returned),
            "matched_count": len(matched), "returned_count": len(returned),
            "offset": arguments.offset, "complete": len(returned) == len(matched),
            "truncated": len(returned) < len(matched),
            "next_offset": end if end < len(matched) else None, **SOURCE}
