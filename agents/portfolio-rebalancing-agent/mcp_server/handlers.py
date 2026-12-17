"""MCP tool handler implementations.

These are thin wrappers that import and delegate to the main tool modules
in the backend. When running as a standalone MCP server, the backend tool
modules are imported directly via sys.path manipulation.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict

# Add the backend directory to sys.path so we can import tool modules
_backend_dir = str(Path(__file__).resolve().parent.parent / "backend")
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

from app.tools.analyze_drift import handle_analyze_drift  # noqa: E402, F401
from app.tools.generate_trades import handle_generate_trades  # noqa: E402, F401
from app.tools.harvest_tax_losses import handle_harvest_tax_losses  # noqa: E402, F401
from app.tools.calculate_risk import handle_calculate_risk  # noqa: E402, F401
from app.tools.check_compliance import handle_check_compliance  # noqa: E402, F401
from app.tools.attribute_performance import handle_attribute_performance  # noqa: E402, F401
from app.tools.optimize_lots import handle_optimize_lots  # noqa: E402, F401
from app.tools.model_scenario import handle_model_scenario  # noqa: E402, F401

__all__ = [
    "handle_analyze_drift",
    "handle_generate_trades",
    "handle_harvest_tax_losses",
    "handle_calculate_risk",
    "handle_check_compliance",
    "handle_attribute_performance",
    "handle_optimize_lots",
    "handle_model_scenario",
]
