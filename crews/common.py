from __future__ import annotations

import json
import re
from pathlib import Path
from string import Template
from typing import Any, Dict, List

import yaml

BASE_DIR = Path(__file__).resolve().parents[1]
CONFIG_DIR = BASE_DIR / "config"


def load_yaml(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def task_output_to_text(output: Any) -> str:
    if output is None:
        return ""
    raw = getattr(output, "raw", None)
    if raw:
        return str(raw).strip()
    json_dict = getattr(output, "json_dict", None)
    if json_dict:
        return json.dumps(json_dict, ensure_ascii=False, indent=2)
    pydantic_obj = getattr(output, "pydantic", None)
    if pydantic_obj:
        try:
            return pydantic_obj.model_dump_json(indent=2)
        except Exception:
            return str(pydantic_obj).strip()
    return str(output).strip()


def extract_json_from_text(text: Any) -> Any:
    if isinstance(text, (dict, list)):
        return text
    if text is None:
        return {}
    raw = str(text).strip()
    if not raw:
        return {}
    raw = re.sub(r"^```(?:json)?", "", raw, flags=re.IGNORECASE).strip()
    raw = re.sub(r"```$", "", raw).strip()
    try:
        return json.loads(raw)
    except Exception:
        match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except Exception:
                pass
    return {"raw": raw}


def json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2)


def build_placeholders(inputs: Dict[str, Any]) -> Dict[str, str]:
    placeholders = {
        "brief_json": json_dumps(inputs.get("brief", {})),
        "limits_json": json_dumps(inputs.get("limits", {})),
        "validation_rules_json": json_dumps(inputs.get("validation_rules", {})),
        "forbidden_claims_json": json_dumps(inputs.get("forbidden_claims", {})),
        "brand_rules_markdown": str(inputs.get("brand_rules_markdown", "")),
        "brief_outputs_json": json_dumps(inputs.get("brief_outputs", {})),
        "sparkmemory_json": json_dumps(inputs.get("sparkmemory", {})),
        "strategy_decision_json": json_dumps(inputs.get("strategy_decision", {})),
        "marketing_outputs_json": json_dumps(inputs.get("marketing_outputs", {})),
        "business_outputs_json": json_dumps(inputs.get("business_outputs", {})),
        "final_report_json": json_dumps(inputs.get("final_report", {})),
        "qa_outputs_json": json_dumps(inputs.get("qa_outputs", {})),
        "revision_request": str(inputs.get("revision_request", "")),
        "web_research_json": json_dumps(inputs.get("web_research", {})),
    }
    return placeholders


def render_template(text: str, placeholders: Dict[str, str]) -> str:
    return Template(text).safe_substitute(placeholders)


def run_configured_crew(crew_key: str, llm: Any, inputs: Dict[str, Any]) -> Dict[str, Any]:
    try:
        from crewai import Agent, Crew, Process, Task
    except ImportError as exc:
        raise SystemExit("CrewAI est manquant. Installe : pip install -r requirements.txt") from exc

    agents_config = load_yaml(CONFIG_DIR / "agents.yaml")
    tasks_config = load_yaml(CONFIG_DIR / "tasks.yaml")
    crews_config = load_yaml(CONFIG_DIR / "crews.yaml")

    crew_cfg = crews_config[crew_key]
    task_ids: List[str] = crew_cfg["tasks"]
    agent_ids: List[str] = crew_cfg["agents"]
    placeholders = build_placeholders(inputs)

    agents: Dict[str, Any] = {}
    for agent_id in agent_ids:
        cfg = agents_config[agent_id]
        agents[agent_id] = Agent(
            role=cfg["role"],
            goal=cfg["goal"],
            backstory=cfg["backstory"],
            allow_delegation=cfg.get("allow_delegation", False),
            verbose=cfg.get("verbose", True),
            llm=llm,
        )

    task_map: Dict[str, Any] = {}
    ordered_tasks: List[Any] = []
    task_cfg_by_id = {task["id"]: task for task in tasks_config}

    for task_id in task_ids:
        cfg = task_cfg_by_id[task_id]
        context = [task_map[ctx_id] for ctx_id in cfg.get("context", []) if ctx_id in task_map]
        description = render_template(cfg["description"], placeholders)
        expected_output = render_template(cfg["expected_output"], placeholders)
        kwargs = {
            "description": description,
            "expected_output": expected_output,
            "agent": agents[cfg["agent"]],
        }
        if context:
            kwargs["context"] = context
        if cfg.get("human_input") is True:
            kwargs["human_input"] = True
        task = Task(**kwargs)
        task_map[task_id] = task
        ordered_tasks.append(task)

    crew = Crew(
        agents=list(agents.values()),
        tasks=ordered_tasks,
        process=Process.sequential,
        verbose=crew_cfg.get("verbose", True),
    )

    result = crew.kickoff()
    raw_outputs: Dict[str, str] = {}
    parsed_outputs: Dict[str, Any] = {}

    result_outputs = getattr(result, "tasks_output", None) or []
    for task_id, task in zip(task_ids, ordered_tasks):
        text = task_output_to_text(getattr(task, "output", None))
        if not text and result_outputs:
            try:
                text = task_output_to_text(result_outputs[task_ids.index(task_id)])
            except Exception:
                text = ""
        raw_outputs[task_id] = text
        parsed_outputs[task_id] = extract_json_from_text(text)

    return {
        "crew": crew_key,
        "raw_outputs": raw_outputs,
        "parsed_outputs": parsed_outputs,
    }
