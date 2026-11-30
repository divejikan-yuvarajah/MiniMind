"""Deterministic analytics for the same catalog used by knowledge search."""

from decimal import Decimal

from core.exceptions import ToolError
from tools.knowledge_search import SOURCE, load_catalog, normalize
from tools.schemas import InventoryInput


def analyze_inventory(arguments: InventoryInput, catalog=None) -> dict:
    catalog = load_catalog() if catalog is None else catalog
    ids = set(map(normalize, arguments.product_ids))
    categories = set(map(normalize, arguments.categories))
    products = [p for p in catalog if (not ids or normalize(p.id) in ids)
                and (not categories or normalize(p.category) in categories)]
    by_price = sorted(products, key=lambda p: (p.price_lkr, p.id))
    operation = arguments.operation
    if operation == "optimize_budget":
        return {**optimize(by_price, arguments), **SOURCE}
    if operation == "compare" and {normalize(p.id) for p in products} != ids:
        raise ToolError("PRODUCT_NOT_FOUND", "One or more comparison IDs are unavailable.")
    count = len(products)
    total = sum(p.price_lkr for p in products)
    cheapest = by_price[0] if count else None
    most_expensive = min(products, key=lambda p: (-p.price_lkr, p.id), default=None)
    prices = {
        "total_purchase_cost_lkr": total,
        "average_unit_price_lkr": str(Decimal(total) / count) if count else None,
        "min_unit_price_lkr": cheapest.price_lkr if cheapest else None,
        "max_unit_price_lkr": most_expensive.price_lkr if most_expensive else None,
        "cheapest": cheapest.model_dump() if cheapest else None,
        "most_expensive": most_expensive.model_dump() if most_expensive else None,
    }
    valuation = {"total_inventory_value_lkr": sum(p.price_lkr * p.stock for p in products)}
    stock = {"total_stock": sum(p.stock for p in products),
             "out_of_stock_count": sum(p.stock == 0 for p in products)}
    counts = {category: sum(p.category == category for p in products)
              for category in sorted({p.category for p in products})}
    data = {
        "summary": {**prices, **valuation, **stock, "category_counts": counts},
        "valuation": valuation, "category_breakdown": {"category_counts": counts},
        "price_statistics": prices, "stock_analysis": stock,
        "compare": {"products": [p.model_dump() for p in by_price]},
    }
    return {"operation": operation, "product_count": count, **data[operation], **SOURCE}


def optimize(products, arguments):
    required = set(map(normalize, arguments.required_ids))
    excluded = set(map(normalize, arguments.excluded_ids))
    eligible = [p for p in products if p.stock > 0 and normalize(p.id) not in excluded]
    selected = [p for p in eligible if normalize(p.id) in required]
    budget = arguments.budget_lkr
    cost = sum(p.price_lkr for p in selected)
    if len(selected) != len(required) or cost > budget:
        raise ToolError("INFEASIBLE_BUDGET", "Required items are unavailable or exceed the budget.")
    # With one unit per product, each cheapest prefix minimizes cost at its size.
    for product in eligible:
        if normalize(product.id) in required:
            continue
        if cost + product.price_lkr > budget:
            break
        selected.append(product)
        cost += product.price_lkr
    return {
        "operation": "optimize_budget", "budget_lkr": budget,
        "selected_products": [{**p.model_dump(), "quantity": 1} for p in selected],
        "total_purchase_cost_lkr": cost, "remaining_budget_lkr": budget - cost,
        "distinct_product_count": len(selected), "optimal": True,
        "objective": ["maximize distinct products", "minimize cost", "break ties by product ID"],
        "constraints": {"within_budget": cost <= budget, "available_stock": all(p.stock > 0 for p in selected),
                        "required_ids_satisfied": required <= {normalize(p.id) for p in selected},
                        "excluded_ids_respected": not excluded.intersection(normalize(p.id) for p in selected),
                        "categories_respected": True, "one_unit_per_product": True},
    }
