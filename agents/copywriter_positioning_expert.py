from __future__ import annotations
from typing import Any, Dict
from .common import create_agent

AGENT_ID = "Copywriter_Positioning_Expert"


def build(llm: Any, agents_config: Dict[str, Any]) -> Any:
    return create_agent(AGENT_ID, llm, agents_config)
