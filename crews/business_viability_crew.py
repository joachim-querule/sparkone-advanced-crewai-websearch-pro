from __future__ import annotations
from typing import Any, Dict
from .common import run_configured_crew


def run_business_viability_crew(llm: Any, inputs: Dict[str, Any]) -> Dict[str, Any]:
    return run_configured_crew("business_viability", llm=llm, inputs=inputs)
