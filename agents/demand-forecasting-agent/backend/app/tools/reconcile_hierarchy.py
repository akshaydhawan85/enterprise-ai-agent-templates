"""Tool: reconcile_hierarchy — top-down / bottom-up / middle-out forecast reconciliation."""

from __future__ import annotations

import math
from typing import Any


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


async def reconcile_hierarchy(
    hierarchy: dict,
    method: str = "middle_out",
) -> dict:
    """Reconcile forecasts across a product hierarchy.

    Parameters
    ----------
    hierarchy : nested dict structure:
        {
            "name": "Total",
            "level": "company",
            "forecast": 10000,
            "children": [
                {"name": "Electronics", "level": "division", "forecast": 6000,
                 "children": [
                     {"name": "SKU-A", "level": "sku", "forecast": 2000},
                     {"name": "SKU-B", "level": "sku", "forecast": 2500},
                     {"name": "SKU-C", "level": "sku", "forecast": 1800},
                 ]},
                ...
            ]
        }
    method : top_down | bottom_up | middle_out
    """
    if method == "top_down":
        result = _top_down(hierarchy)
    elif method == "bottom_up":
        result = _bottom_up(hierarchy)
    elif method == "middle_out":
        result = _middle_out(hierarchy)
    else:
        return {"error": f"Unknown method: {method}"}

    adjustments = _collect_adjustments(hierarchy, result)

    return {
        "method": method,
        "reconciled_tree": result,
        "adjustments": adjustments,
        "is_consistent": _check_consistency(result),
    }


def _get_leaf_sum(node: dict) -> float:
    """Recursively sum leaf-level forecasts."""
    children = node.get("children", [])
    if not children:
        return node.get("forecast", 0.0)
    return sum(_get_leaf_sum(c) for c in children)


def _top_down(node: dict) -> dict:
    """Top-down: keep parent forecast, distribute to children proportionally."""
    result = {
        "name": node["name"],
        "level": node.get("level", ""),
        "forecast": node["forecast"],
        "original_forecast": node["forecast"],
        "children": [],
    }

    children = node.get("children", [])
    if not children:
        return result

    # Proportional disaggregation
    child_sum = sum(c.get("forecast", 0.0) for c in children)
    if child_sum == 0:
        # Equal split
        share = node["forecast"] / len(children)
        for c in children:
            child_copy = dict(c)
            child_copy["forecast"] = share
            result["children"].append(_top_down(child_copy))
    else:
        for c in children:
            proportion = c.get("forecast", 0.0) / child_sum
            child_copy = dict(c)
            child_copy["forecast"] = node["forecast"] * proportion
            result["children"].append(_top_down(child_copy))

    return result


def _bottom_up(node: dict) -> dict:
    """Bottom-up: keep leaf forecasts, aggregate parents."""
    children = node.get("children", [])

    if not children:
        return {
            "name": node["name"],
            "level": node.get("level", ""),
            "forecast": node.get("forecast", 0.0),
            "original_forecast": node.get("forecast", 0.0),
            "children": [],
        }

    reconciled_children = [_bottom_up(c) for c in children]
    aggregated = sum(c["forecast"] for c in reconciled_children)

    return {
        "name": node["name"],
        "level": node.get("level", ""),
        "forecast": aggregated,
        "original_forecast": node.get("forecast", 0.0),
        "children": reconciled_children,
    }


def _middle_out(node: dict) -> dict:
    """Middle-out: forecast at middle level, aggregate up, disaggregate down.

    The 'middle' level is identified as nodes that have children which are leaves.
    """
    children = node.get("children", [])

    if not children:
        return {
            "name": node["name"],
            "level": node.get("level", ""),
            "forecast": node.get("forecast", 0.0),
            "original_forecast": node.get("forecast", 0.0),
            "children": [],
        }

    # Check if this is a middle node (children are leaves)
    all_children_are_leaves = all(not c.get("children") for c in children)

    if all_children_are_leaves:
        # This IS the middle level: keep our forecast, distribute to children
        child_sum = sum(c.get("forecast", 0.0) for c in children)
        reconciled_children = []
        for c in children:
            proportion = c.get("forecast", 0.0) / child_sum if child_sum > 0 else 1.0 / len(children)
            reconciled_children.append({
                "name": c["name"],
                "level": c.get("level", ""),
                "forecast": round(node["forecast"] * proportion, 2),
                "original_forecast": c.get("forecast", 0.0),
                "children": [],
            })
        return {
            "name": node["name"],
            "level": node.get("level", ""),
            "forecast": node["forecast"],
            "original_forecast": node.get("forecast", 0.0),
            "children": reconciled_children,
        }
    else:
        # Above middle: aggregate up from children
        reconciled_children = [_middle_out(c) for c in children]
        aggregated = sum(c["forecast"] for c in reconciled_children)
        return {
            "name": node["name"],
            "level": node.get("level", ""),
            "forecast": round(aggregated, 2),
            "original_forecast": node.get("forecast", 0.0),
            "children": reconciled_children,
        }


def _collect_adjustments(original: dict, reconciled: dict) -> list[dict]:
    """Collect all nodes where forecast changed."""
    adjustments = []
    orig_fc = original.get("forecast", 0.0)
    recon_fc = reconciled.get("forecast", 0.0)

    if abs(orig_fc - recon_fc) > 0.01:
        adjustments.append({
            "name": original["name"],
            "level": original.get("level", ""),
            "original": round(orig_fc, 2),
            "reconciled": round(recon_fc, 2),
            "delta": round(recon_fc - orig_fc, 2),
            "delta_pct": round((recon_fc - orig_fc) / orig_fc * 100, 1) if orig_fc != 0 else 0.0,
        })

    orig_children = original.get("children", [])
    recon_children = reconciled.get("children", [])
    for oc, rc in zip(orig_children, recon_children):
        adjustments.extend(_collect_adjustments(oc, rc))

    return adjustments


def _check_consistency(node: dict) -> bool:
    """Check that parent forecast == sum of children."""
    children = node.get("children", [])
    if not children:
        return True

    child_sum = sum(c["forecast"] for c in children)
    if abs(node["forecast"] - child_sum) > 0.1:
        return False

    return all(_check_consistency(c) for c in children)


TOOL_DEF = {
    "name": "reconcile_hierarchy",
    "description": "Reconcile forecasts across a product hierarchy using top-down, bottom-up, or middle-out methods. Ensures sum consistency between parent and child nodes.",
    "parameters": {
        "type": "object",
        "properties": {
            "hierarchy": {
                "type": "object",
                "description": "Nested hierarchy: {name, level, forecast, children: [...]}",
            },
            "method": {
                "type": "string",
                "enum": ["top_down", "bottom_up", "middle_out"],
                "default": "middle_out",
            },
        },
        "required": ["hierarchy"],
    },
}
