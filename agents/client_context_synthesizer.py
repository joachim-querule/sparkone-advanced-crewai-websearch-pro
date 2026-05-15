from __future__ import annotations
from typing import Any, Dict
from .common import create_agent

AGENT_ID = "Client_Context_Synthesizer"


def build(llm: Any, agents_config: Dict[str, Any]) -> Any:
    return create_agent(AGENT_ID, llm, agents_config)
