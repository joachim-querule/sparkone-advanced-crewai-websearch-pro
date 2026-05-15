from __future__ import annotations
from typing import Any, Dict
from .common import run_configured_crew


def run_validation_quality_crew(llm: Any, inputs: Dict[str, Any]) -> Dict[str, Any]:
    return run_configured_crew("validation_quality", llm=llm, inputs=inputs)
