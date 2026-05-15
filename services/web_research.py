from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List


DEFAULT_ENDPOINT = "https://ollama.com/api/web_search"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_nested(data: Dict[str, Any], dotted: str, default: Any = "") -> Any:
    value: Any = data
    for part in dotted.split("."):
        if not isinstance(value, dict):
            return default
        value = value.get(part, default)
    return value


def bool_from_env(name: str, default: bool = False) -> bool:
    value = os.getenv(name, "").strip().lower()
    if value in {"1", "true", "vrai", "yes", "oui", "on", "enabled", "active"}:
        return True
    if value in {"0", "false", "faux", "no", "non", "off", "disabled", "desactive", "désactivé"}:
        return False
    return default


def is_web_search_enabled(args: Any) -> bool:
    """Détermine si la recherche web est activée.

    Priorité : --disable-web-search > --enable-web-search > variable .env.
    """
    if getattr(args, "disable_web_search", False):
        return False
    if getattr(args, "enable_web_search", False):
        return True
    return bool_from_env("SPARKONE_ENABLE_WEB_SEARCH", default=False)


def build_disabled_web_research(reason: str = "Recherche web désactivée.") -> Dict[str, Any]:
    return {
        "enabled": False,
        "provider": "ollama_web_search",
        "generated_at": utc_now_iso(),
        "status": "disabled",
        "reason": reason,
        "queries": [],
        "results_by_query": [],
        "sources": [],
        "agent_usage_rules": [
            "Ne pas prétendre avoir utilisé le web.",
            "Formuler les éléments marché/SEO comme hypothèses à valider si aucune source n'est fournie.",
        ],
    }


def _clean_piece(value: Any) -> str:
    text = str(value or "").strip()
    return " ".join(text.split())


def _append_unique(items: List[Dict[str, str]], item: Dict[str, str], max_items: int) -> None:
    query = item.get("query", "").strip().lower()
    if not query:
        return
    if any(existing.get("query", "").strip().lower() == query for existing in items):
        return
    if len(items) < max_items:
        items.append(item)


def build_web_queries(brief: Dict[str, Any], max_queries: int = 5) -> List[Dict[str, str]]:
    """Construit des requêtes web prudentes à partir du brief.

    Les requêtes sont volontairement générales : elles enrichissent le diagnostic,
    sans prétendre remplacer une étude de marché complète.
    """
    brand = _clean_piece(get_nested(brief, "brand_identity.brand_name"))
    activity = _clean_piece(get_nested(brief, "brand_identity.main_activity"))
    offer = _clean_piece(get_nested(brief, "marketing_business_goals.main_product_or_service"))
    geo = _clean_piece(get_nested(brief, "marketing_business_goals.targeting.geographic"))
    sector = _clean_piece(get_nested(brief, "marketing_business_goals.targeting.sector"))
    niche = _clean_piece(get_nested(brief, "marketing_business_goals.targeting.niche"))
    target = _clean_piece(get_nested(brief, "marketing_business_goals.targeting.demographic"))

    core = offer or activity or sector or brand or "activité TPE"
    context = " ".join(part for part in [core, sector, niche, geo] if part)
    market_context = " ".join(part for part in [activity or offer, geo or "France"] if part)

    queries: List[Dict[str, str]] = []
    _append_unique(queries, {
        "purpose": "market_analysis",
        "query": f"tendances marché {market_context} clients attentes 2026",
        "why": "Enrichir l'analyse marché avec des tendances récentes et des attentes clients.",
    }, max_queries)
    _append_unique(queries, {
        "purpose": "seo_strategy",
        "query": f"mots clés SEO {core} {geo or 'France'} intention recherche",
        "why": "Identifier des formulations SEO réalistes en français.",
    }, max_queries)
    _append_unique(queries, {
        "purpose": "competitive_inspiration",
        "query": f"exemples concurrents marques {context} positionnement",
        "why": "Repérer des inspirations de positionnement sans faire d'audit concurrentiel lourd.",
    }, max_queries)
    _append_unique(queries, {
        "purpose": "business_viability",
        "query": f"prix offres {core} {geo or 'France'} TPE budget marketing",
        "why": "Apporter des repères prudents sur les prix, le budget ou la maturité de l'offre.",
    }, max_queries)
    if target:
        _append_unique(queries, {
            "purpose": "persona_insight",
            "query": f"motivations achat {target} {core} {geo or 'France'}",
            "why": "Améliorer les hypothèses personas à valider.",
        }, max_queries)
    return queries[:max_queries]


def call_ollama_web_search(query: str, *, api_key: str, endpoint: str, max_results: int, timeout: int) -> Dict[str, Any]:
    payload = json.dumps({"query": query, "max_results": max_results}).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    request = urllib.request.Request(endpoint, data=payload, headers=headers, method="POST")
    started = time.time()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
            data = json.loads(body)
            return {
                "ok": True,
                "status_code": getattr(response, "status", None),
                "duration_seconds": round(time.time() - started, 2),
                "data": data,
            }
    except urllib.error.HTTPError as exc:
        error_body = ""
        try:
            error_body = exc.read().decode("utf-8", errors="replace")[:1000]
        except Exception:
            pass
        return {
            "ok": False,
            "status_code": exc.code,
            "duration_seconds": round(time.time() - started, 2),
            "error": f"HTTPError: {exc.reason}",
            "error_body": error_body,
        }
    except Exception as exc:
        return {
            "ok": False,
            "duration_seconds": round(time.time() - started, 2),
            "error": f"{type(exc).__name__}: {exc}",
        }


def run_controlled_web_research(
    *,
    brief: Dict[str, Any],
    brief_outputs: Dict[str, Any],
    strategy_decision: Dict[str, Any],
    options: Dict[str, Any],
) -> Dict[str, Any]:
    """Exécute une recherche web contrôlée via Ollama Web Search.

    Le résultat est conçu pour être injecté aux agents sous forme de corpus borné.
    Les agents ne reçoivent jamais la clé API.
    """
    max_queries = int(options.get("max_queries", 5) or 5)
    max_results = max(1, min(int(options.get("max_results", 5) or 5), 10))
    timeout = int(options.get("timeout", 25) or 25)
    endpoint = str(options.get("endpoint") or DEFAULT_ENDPOINT)
    api_key = str(options.get("api_key") or "").strip()
    dry_run = bool(options.get("dry_run", False))

    queries = build_web_queries(brief, max_queries=max_queries)
    research: Dict[str, Any] = {
        "enabled": True,
        "provider": "ollama_web_search",
        "endpoint": endpoint,
        "generated_at": utc_now_iso(),
        "status": "planned" if dry_run else "running",
        "max_queries": max_queries,
        "max_results_per_query": max_results,
        "queries": queries,
        "results_by_query": [],
        "sources": [],
        "agent_usage_rules": [
            "Utiliser les résultats web uniquement comme contexte complémentaire, jamais comme vérité absolue.",
            "Distinguer explicitement les faits du brief, les informations issues du web et les hypothèses à valider.",
            "Ne pas produire d'analyse concurrentielle lourde : rester au niveau SparkOne.",
            "Citer les source_id utilisés dans les champs source_ids_used lorsque c'est pertinent.",
            "Si les résultats web sont pauvres ou absents, écrire 'recherche web insuffisante' au lieu d'inventer.",
        ],
        "brief_decision_context": strategy_decision,
        "brief_completion_score": (brief_outputs.get("brief_intake_analysis") or {}).get("brief_completion_score") if isinstance(brief_outputs.get("brief_intake_analysis"), dict) else None,
    }

    if dry_run:
        research["status"] = "dry_run"
        research["note"] = "Aucun appel réseau exécuté : seules les requêtes prévues sont affichées."
        return research

    if not api_key and "ollama.com" in endpoint:
        research["status"] = "error"
        research["error"] = "OLLAMA_API_KEY est requis pour l'endpoint Ollama Cloud Web Search."
        return research

    source_counter = 1
    for query_item in queries:
        query = query_item["query"]
        response = call_ollama_web_search(query, api_key=api_key, endpoint=endpoint, max_results=max_results, timeout=timeout)
        normalized_results = []
        if response.get("ok"):
            raw_results = (response.get("data") or {}).get("results", [])
            for raw in raw_results[:max_results]:
                source_id = f"WEB-{source_counter:03d}"
                source_counter += 1
                source = {
                    "source_id": source_id,
                    "query": query,
                    "purpose": query_item.get("purpose"),
                    "title": _clean_piece(raw.get("title"))[:220],
                    "url": _clean_piece(raw.get("url")),
                    "content": _clean_piece(raw.get("content"))[:1200],
                }
                normalized_results.append(source)
                research["sources"].append(source)
        research["results_by_query"].append({
            "query": query,
            "purpose": query_item.get("purpose"),
            "why": query_item.get("why"),
            "ok": bool(response.get("ok")),
            "status_code": response.get("status_code"),
            "duration_seconds": response.get("duration_seconds"),
            "error": response.get("error"),
            "result_count": len(normalized_results),
            "source_ids": [item["source_id"] for item in normalized_results],
        })

    research["status"] = "completed" if research["sources"] else "completed_no_results"
    research["source_count"] = len(research["sources"])
    return research


def render_web_research_markdown(web_research: Dict[str, Any]) -> str:
    lines = [
        "# Rapport de recherche web contrôlée",
        "",
        f"- Statut : {web_research.get('status')}",
        f"- Provider : {web_research.get('provider')}",
        f"- Généré le : {web_research.get('generated_at')}",
        f"- Nombre de sources : {len(web_research.get('sources', []) or [])}",
        "",
        "## Règles d'utilisation par les agents",
        "",
    ]
    for rule in web_research.get("agent_usage_rules", []) or []:
        lines.append(f"- {rule}")
    lines.extend(["", "## Requêtes", ""])
    for item in web_research.get("queries", []) or []:
        lines.append(f"- **{item.get('purpose')}** — {item.get('query')}")
    lines.extend(["", "## Sources", ""])
    for source in web_research.get("sources", []) or []:
        lines.append(f"### {source.get('source_id')} — {source.get('title') or 'Sans titre'}")
        lines.append(f"- URL : {source.get('url')}")
        lines.append(f"- Usage : {source.get('purpose')}")
        lines.append(f"- Extrait : {source.get('content')}")
        lines.append("")
    if not web_research.get("sources"):
        lines.append("Aucune source exploitable n'a été récupérée.")
    return "\n".join(lines)
