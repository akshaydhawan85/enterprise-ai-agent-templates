"""Tool: Pareto analysis of defect types (vital few vs trivial many)."""

from __future__ import annotations

from typing import Any


TOOL_DEFINITION = {
    "name": "analyze_pareto",
    "description": (
        "Perform Pareto analysis on defect data to identify the vital few categories "
        "causing the majority of issues (80/20 rule). Returns sorted categories, "
        "cumulative percentages, and identifies the vital few vs trivial many."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "defect_counts": {
                "type": "object",
                "description": "Dictionary mapping defect category names to their counts",
                "additionalProperties": {"type": "integer"},
            },
            "threshold": {
                "type": "number",
                "description": "Cumulative percentage threshold for vital few (default 80%)",
                "default": 80.0,
            },
        },
        "required": ["defect_counts"],
    },
}


def analyze_pareto(
    defect_counts: dict[str, int],
    threshold: float = 80.0,
) -> dict[str, Any]:
    """Perform Pareto analysis on defect count data.

    Args:
        defect_counts: Mapping of defect category to count.
        threshold: Cumulative percentage threshold for vital few (default 80%).

    Returns:
        Pareto analysis results with categories, cumulative %, vital few, and trivial many.
    """
    if not defect_counts:
        raise ValueError("defect_counts cannot be empty")

    if threshold <= 0 or threshold > 100:
        raise ValueError("Threshold must be between 0 and 100")

    # Sort by count descending
    sorted_items = sorted(defect_counts.items(), key=lambda x: x[1], reverse=True)
    categories = [item[0] for item in sorted_items]
    counts = [item[1] for item in sorted_items]

    total = sum(counts)
    if total == 0:
        raise ValueError("Total defect count is zero")

    # Calculate cumulative percentages
    cumulative = 0.0
    cumulative_percentages = []
    for count in counts:
        cumulative += count
        cumulative_percentages.append(round((cumulative / total) * 100, 1))

    # Identify vital few (categories that account for threshold% of defects)
    vital_few = []
    trivial_many = []
    for i, cum_pct in enumerate(cumulative_percentages):
        if not vital_few or cumulative_percentages[len(vital_few) - 1] < threshold:
            vital_few.append(categories[i])
        else:
            trivial_many.append(categories[i])

    vital_few_count = sum(defect_counts[cat] for cat in vital_few)
    vital_few_pct = round((vital_few_count / total) * 100, 1)

    return {
        "categories": categories,
        "counts": counts,
        "percentages": [round((c / total) * 100, 1) for c in counts],
        "cumulative_percentages": cumulative_percentages,
        "vital_few": vital_few,
        "trivial_many": trivial_many,
        "vital_few_count": len(vital_few),
        "trivial_many_count": len(trivial_many),
        "vital_few_percentage": vital_few_pct,
        "total_defects": total,
        "total_categories": len(categories),
        "insight": (
            f"The top {len(vital_few)} defect type(s) ({', '.join(vital_few)}) "
            f"account for {vital_few_pct}% of all defects. "
            f"Focus improvement efforts on these vital few categories."
        ),
    }


def analyze_pareto_tool(params: dict[str, Any]) -> dict[str, Any]:
    """Execute the Pareto analysis tool."""
    defect_counts = params["defect_counts"]
    threshold = params.get("threshold", 80.0)

    # Convert string keys with int values
    cleaned = {str(k): int(v) for k, v in defect_counts.items()}

    return analyze_pareto(cleaned, threshold)
