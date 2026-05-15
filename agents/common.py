from __future__ import annotations
from typing import Any, Dict


def create_agent(agent_id: str, llm: Any, agents_config: Dict[str, Any]) -> Any:
    from crewai import Agent
    cfg = agents_config[agent_id]
    return Agent(
        role=cfg["role"],
        goal=cfg["goal"],
        backstory=cfg["backstory"],
        allow_delegation=cfg.get("allow_delegation", False),
        verbose=cfg.get("verbose", True),
        llm=llm,
    )
