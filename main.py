"""
SparkOne Advanced Crew — Briefing, Strategy & Validation System
================================================================

Prototype CrewAI multi-crews pour GleamGen / SparkOne.

Commandes principales :
    python main.py --brief data/client_brief_full.json
    python main.py --brief data/client_brief_full.json --interactive-validation
    python main.py --brief data/client_brief_incomplete_example.json
    python main.py --brief-text "Nom: Atelier Nova. Activité: studio photo premium. Objectif: obtenir 15 demandes de devis."
    python main.py --interactive-brief
    python main.py --questionnaire-brief
    python main.py --check-config

Le programme ne publie rien, ne se connecte à aucun outil externe marketing
et maintient les livrables en WAITING_APPROVAL tant qu'un humain ne valide pas.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

try:
    import yaml
except ImportError as exc:
    raise SystemExit("PyYAML est manquant. Installe : pip install -r requirements.txt") from exc

try:
    from dotenv import load_dotenv
except ImportError as exc:
    raise SystemExit("python-dotenv est manquant. Installe : pip install -r requirements.txt") from exc

from crews.brief_intelligence_crew import run_brief_intelligence_crew
from crews.marketing_strategy_crew import run_marketing_strategy_crew
from crews.business_viability_crew import run_business_viability_crew
from crews.validation_quality_crew import run_validation_quality_crew
from crews.revision_crew import run_revision_crew
from services.web_research import (
    build_disabled_web_research,
    is_web_search_enabled,
    render_web_research_markdown,
    run_controlled_web_research,
)

BASE_DIR = Path(__file__).resolve().parent
CONFIG_DIR = BASE_DIR / "config"
DATA_DIR = BASE_DIR / "data"
CLIENTS_DIR = DATA_DIR / "clients"
CLI_BRIEFS_DIR = DATA_DIR / "cli_briefs"
OUTPUT_DIR = BASE_DIR / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)

DEFAULT_BRIEF_PATH = DATA_DIR / "client_brief_full.json"
REPORT_MD_PATH = OUTPUT_DIR / "sparkone_advanced_report.md"
REPORT_JSON_PATH = OUTPUT_DIR / "sparkone_advanced_report.json"
QA_JSON_PATH = OUTPUT_DIR / "qa_report.json"
HUMAN_VALIDATION_JSON_PATH = OUTPUT_DIR / "human_validation.json"
SPARKMEMORY_JSON_PATH = OUTPUT_DIR / "sparkmemory_client.json"
MEMORY_EVENTS_PATH = OUTPUT_DIR / "sparkmemory_events.jsonl"
WEB_RESEARCH_JSON_PATH = OUTPUT_DIR / "web_research_report.json"
WEB_RESEARCH_MD_PATH = OUTPUT_DIR / "web_research_report.md"


def slugify(value: str) -> str:
    """Transforme un nom client ou un nom de fichier en dossier sûr."""
    value = value.strip().lower() or "client"
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-") or "client"


def configure_output_paths(output_dir: Path) -> None:
    """Configure les fichiers de sortie pour un client donné.

    En mode multi-clients, chaque brief écrit dans son propre sous-dossier
    pour éviter d'écraser les rapports précédents.
    """
    global OUTPUT_DIR, REPORT_MD_PATH, REPORT_JSON_PATH, QA_JSON_PATH
    global HUMAN_VALIDATION_JSON_PATH, SPARKMEMORY_JSON_PATH, MEMORY_EVENTS_PATH
    global WEB_RESEARCH_JSON_PATH, WEB_RESEARCH_MD_PATH

    OUTPUT_DIR = output_dir
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_MD_PATH = OUTPUT_DIR / "sparkone_advanced_report.md"
    REPORT_JSON_PATH = OUTPUT_DIR / "sparkone_advanced_report.json"
    QA_JSON_PATH = OUTPUT_DIR / "qa_report.json"
    HUMAN_VALIDATION_JSON_PATH = OUTPUT_DIR / "human_validation.json"
    SPARKMEMORY_JSON_PATH = OUTPUT_DIR / "sparkmemory_client.json"
    MEMORY_EVENTS_PATH = OUTPUT_DIR / "sparkmemory_events.jsonl"
    WEB_RESEARCH_JSON_PATH = OUTPUT_DIR / "web_research_report.json"
    WEB_RESEARCH_MD_PATH = OUTPUT_DIR / "web_research_report.md"

EXPECTED_SECTIONS = [
    "brand_identity",
    "project_status",
    "development_stage",
    "legal_status",
    "marketing_business_goals",
    "offers_value_proposition",
    "financial_goals",
    "targets_personas",
    "tone_style_branding",
    "online_presence_tools",
    "resources_content_inspirations",
]

BRIEF_TEMPLATE: Dict[str, Any] = {
    "brand_identity": {
        "brand_name": "",
        "website": "",
        "slogan": "",
        "main_activity": "",
        "company_age": "",
    },
    "project_status": {
        "is_launched": False,
        "launch_date": "",
        "milestones": [],
    },
    "development_stage": {
        "stage": "idea",
        "product_market_fit_validated": False,
        "customer_feedback": [],
    },
    "legal_status": {
        "legal_form": "",
        "number_of_founders": 0,
        "capital_distribution": "",
    },
    "marketing_business_goals": {
        "three_month_goals": [],
        "main_product_or_service": "",
        "targeting": {
            "geographic": "",
            "demographic": "",
            "sector": "",
            "niche": "",
        },
        "priority_objective": "other",
    },
    "offers_value_proposition": {
        "offer_type": "service",
        "offer_lifecycle_stage": "launch",
        "differentiating_value_proposition": "",
        "average_price": 0,
        "average_margin": "",
    },
    "financial_goals": {
        "one_year_revenue_target": 0,
        "three_to_five_year_revenue_target": 0,
        "break_even_estimated": False,
        "break_even_deadline": "",
        "monthly_marketing_budget": 0,
        "annual_marketing_budget": 0,
        "fundraising_planned": False,
        "fundraising_amount": 0,
        "fundraising_purpose": "",
        "starting_funds": {
            "personal_contribution": 0,
            "initial_capital": 0,
            "loans": 0,
            "grants": 0,
        },
    },
    "targets_personas": {
        "ideal_customer_profiles": [],
        "problems_solved": [],
        "buying_motivations": [],
        "distinct_targets": [],
    },
    "tone_style_branding": {
        "communication_tone": "",
        "visual_identity_available": False,
        "colors": [],
        "typographies": [],
        "logo_available": False,
        "mandatory_keywords": [],
        "forbidden_keywords": [],
    },
    "online_presence_tools": {
        "channels_used": [],
        "email_database_available": False,
        "crm_used": "",
        "number_of_contacts": 0,
        "marketing_analytics_tools": [],
    },
    "resources_content_inspirations": {
        "existing_content": [],
        "documents_to_analyze": [],
        "competitors_or_inspirations": [],
        "previous_marketing_results": "",
        "lessons_learned": "",
        "absolute_restrictions": [],
    },
}

# ---------------------------------------------------------------------------
# IO helpers
# ---------------------------------------------------------------------------


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_yaml(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def save_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def append_memory_event(event_type: str, payload: Dict[str, Any]) -> None:
    event = {
        "timestamp": utc_now_iso(),
        "event_type": event_type,
        "payload": payload,
    }
    with MEMORY_EVENTS_PATH.open("a", encoding="utf-8") as file:
        file.write(json.dumps(event, ensure_ascii=False) + "\n")


def load_brief(path: Path) -> Dict[str, Any]:
    if not path.exists():
        raise SystemExit(f"Brief introuvable : {path}")

    suffix = path.suffix.lower()
    if suffix == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
    elif suffix in {".yaml", ".yml"}:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    elif suffix == ".md":
        raw = parse_markdown_brief(path.read_text(encoding="utf-8"))
    elif suffix == ".txt":
        raw = brief_from_free_text(path.read_text(encoding="utf-8"), source_label=str(path))
    else:
        raise SystemExit("Format de brief non supporté. Utilise JSON, YAML, Markdown ou TXT.")

    if not isinstance(raw, dict):
        raise SystemExit("Le brief doit être convertible en objet/dictionnaire.")
    return normalize_brief(raw)


def parse_markdown_brief(markdown: str) -> Dict[str, Any]:
    """Parseur simple pour un brief Markdown.

    Le parseur accepte des lignes du type `Champ: valeur`. Les sections non
    détectées restent vides, puis le Brief Intelligence Crew posera les questions
    manquantes. Le Markdown brut est conservé dans documents_to_analyze.
    """
    data = deepcopy(BRIEF_TEMPLATE)
    flat: Dict[str, str] = {}
    for line in markdown.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower().replace(" ", "_").replace("-", "_")
        value = value.strip()
        if key and value:
            flat[key] = value

    aliases = {
        "brand_name": ("brand_identity", "brand_name"),
        "nom": ("brand_identity", "brand_name"),
        "entreprise": ("brand_identity", "brand_name"),
        "website": ("brand_identity", "website"),
        "site": ("brand_identity", "website"),
        "main_activity": ("brand_identity", "main_activity"),
        "activité": ("brand_identity", "main_activity"),
        "offre": ("marketing_business_goals", "main_product_or_service"),
        "main_product_or_service": ("marketing_business_goals", "main_product_or_service"),
        "tone": ("tone_style_branding", "communication_tone"),
        "ton": ("tone_style_branding", "communication_tone"),
    }
    for key, value in flat.items():
        target = aliases.get(key)
        if not target:
            continue
        section, field = target
        data[section][field] = value

    data["resources_content_inspirations"]["documents_to_analyze"].append(
        {"type": "markdown_brief_raw", "content_preview": markdown[:5000]}
    )
    return data




def split_cli_values(value: str) -> List[str]:
    """Découpe proprement une saisie CLI en liste de valeurs."""
    if not value:
        return []
    parts = re.split(r"[,;\n]+", value)
    return [part.strip(" -•\t") for part in parts if part.strip(" -•\t")]


def parse_bool_from_text(value: str, default: bool = False) -> bool:
    normalized = (value or "").strip().lower()
    if normalized in {"oui", "true", "vrai", "yes", "y", "1", "lancé", "lancee", "lancée"}:
        return True
    if normalized in {"non", "false", "faux", "no", "n", "0"}:
        return False
    return default


def parse_number_from_text(value: str, default: float = 0) -> float:
    match = re.search(r"-?\d+(?:[\s.]\d{3})*(?:[,.]\d+)?", value or "")
    if not match:
        return default
    raw = match.group(0).replace(" ", "").replace(".", "").replace(",", ".")
    try:
        number = float(raw)
    except ValueError:
        return default
    return int(number) if number.is_integer() else number


def apply_cli_field(data: Dict[str, Any], key: str, value: str) -> bool:
    """Mappe des libellés naturels FR/EN vers le schéma SparkOne.

    Exemple accepté : `Nom: Atelier Nova`, `Objectifs: générer 15 leads; clarifier l'offre`.
    La fonction reste volontairement tolérante pour permettre des tests rapides.
    """
    normalized_key = (
        key.strip().lower()
        .replace("é", "e").replace("è", "e").replace("ê", "e").replace("à", "a")
        .replace("ç", "c").replace("'", " ").replace("-", "_").replace(" ", "_")
    )
    value = value.strip()
    if not normalized_key or not value:
        return False

    aliases = {
        "nom": ("brand_identity", "brand_name", "str"),
        "nom_entreprise": ("brand_identity", "brand_name", "str"),
        "entreprise": ("brand_identity", "brand_name", "str"),
        "marque": ("brand_identity", "brand_name", "str"),
        "brand": ("brand_identity", "brand_name", "str"),
        "brand_name": ("brand_identity", "brand_name", "str"),
        "site": ("brand_identity", "website", "str"),
        "site_web": ("brand_identity", "website", "str"),
        "website": ("brand_identity", "website", "str"),
        "slogan": ("brand_identity", "slogan", "str"),
        "activite": ("brand_identity", "main_activity", "str"),
        "secteur": ("brand_identity", "main_activity", "str"),
        "main_activity": ("brand_identity", "main_activity", "str"),
        "age": ("brand_identity", "company_age", "str"),
        "anciennete": ("brand_identity", "company_age", "str"),
        "company_age": ("brand_identity", "company_age", "str"),
        "lance": ("project_status", "is_launched", "bool"),
        "is_launched": ("project_status", "is_launched", "bool"),
        "date_lancement": ("project_status", "launch_date", "str"),
        "launch_date": ("project_status", "launch_date", "str"),
        "jalons": ("project_status", "milestones", "list"),
        "milestones": ("project_status", "milestones", "list"),
        "stade": ("development_stage", "stage", "str"),
        "stage": ("development_stage", "stage", "str"),
        "pmf": ("development_stage", "product_market_fit_validated", "bool"),
        "product_market_fit": ("development_stage", "product_market_fit_validated", "bool"),
        "retours_clients": ("development_stage", "customer_feedback", "list"),
        "feedback": ("development_stage", "customer_feedback", "list"),
        "statut_juridique": ("legal_status", "legal_form", "str"),
        "forme_juridique": ("legal_status", "legal_form", "str"),
        "legal_form": ("legal_status", "legal_form", "str"),
        "fondateurs": ("legal_status", "number_of_founders", "number"),
        "number_of_founders": ("legal_status", "number_of_founders", "number"),
        "repartition_capital": ("legal_status", "capital_distribution", "str"),
        "capital_distribution": ("legal_status", "capital_distribution", "str"),
        "objectif": ("marketing_business_goals", "three_month_goals", "list"),
        "objectifs": ("marketing_business_goals", "three_month_goals", "list"),
        "objectifs_3_mois": ("marketing_business_goals", "three_month_goals", "list"),
        "three_month_goals": ("marketing_business_goals", "three_month_goals", "list"),
        "offre": ("marketing_business_goals", "main_product_or_service", "str"),
        "offre_principale": ("marketing_business_goals", "main_product_or_service", "str"),
        "service": ("marketing_business_goals", "main_product_or_service", "str"),
        "produit": ("marketing_business_goals", "main_product_or_service", "str"),
        "main_product_or_service": ("marketing_business_goals", "main_product_or_service", "str"),
        "objectif_prioritaire": ("marketing_business_goals", "priority_objective", "str"),
        "priority_objective": ("marketing_business_goals", "priority_objective", "str"),
        "zone": ("marketing_business_goals.targeting", "geographic", "str"),
        "geographie": ("marketing_business_goals.targeting", "geographic", "str"),
        "geographic": ("marketing_business_goals.targeting", "geographic", "str"),
        "cible": ("marketing_business_goals.targeting", "demographic", "str"),
        "cibles": ("marketing_business_goals.targeting", "demographic", "str"),
        "demographic": ("marketing_business_goals.targeting", "demographic", "str"),
        "niche": ("marketing_business_goals.targeting", "niche", "str"),
        "type_offre": ("offers_value_proposition", "offer_type", "str"),
        "offer_type": ("offers_value_proposition", "offer_type", "str"),
        "maturite_offre": ("offers_value_proposition", "offer_lifecycle_stage", "str"),
        "offer_lifecycle_stage": ("offers_value_proposition", "offer_lifecycle_stage", "str"),
        "proposition_valeur": ("offers_value_proposition", "differentiating_value_proposition", "str"),
        "valeur": ("offers_value_proposition", "differentiating_value_proposition", "str"),
        "prix": ("offers_value_proposition", "average_price", "number"),
        "prix_moyen": ("offers_value_proposition", "average_price", "number"),
        "average_price": ("offers_value_proposition", "average_price", "number"),
        "marge": ("offers_value_proposition", "average_margin", "str"),
        "average_margin": ("offers_value_proposition", "average_margin", "str"),
        "ca_1_an": ("financial_goals", "one_year_revenue_target", "number"),
        "objectif_ca_1_an": ("financial_goals", "one_year_revenue_target", "number"),
        "one_year_revenue_target": ("financial_goals", "one_year_revenue_target", "number"),
        "budget_marketing": ("financial_goals", "monthly_marketing_budget", "number"),
        "budget_mensuel": ("financial_goals", "monthly_marketing_budget", "number"),
        "monthly_marketing_budget": ("financial_goals", "monthly_marketing_budget", "number"),
        "personas": ("targets_personas", "ideal_customer_profiles", "list"),
        "clients_ideaux": ("targets_personas", "ideal_customer_profiles", "list"),
        "problemes": ("targets_personas", "problems_solved", "list"),
        "douleurs": ("targets_personas", "problems_solved", "list"),
        "motivations": ("targets_personas", "buying_motivations", "list"),
        "ton": ("tone_style_branding", "communication_tone", "str"),
        "tone": ("tone_style_branding", "communication_tone", "str"),
        "communication_tone": ("tone_style_branding", "communication_tone", "str"),
        "couleurs": ("tone_style_branding", "colors", "list"),
        "colors": ("tone_style_branding", "colors", "list"),
        "mots_cles_obligatoires": ("tone_style_branding", "mandatory_keywords", "list"),
        "mandatory_keywords": ("tone_style_branding", "mandatory_keywords", "list"),
        "mots_interdits": ("tone_style_branding", "forbidden_keywords", "list"),
        "forbidden_keywords": ("tone_style_branding", "forbidden_keywords", "list"),
        "canaux": ("online_presence_tools", "channels_used", "list"),
        "channels": ("online_presence_tools", "channels_used", "list"),
        "channels_used": ("online_presence_tools", "channels_used", "list"),
        "crm": ("online_presence_tools", "crm_used", "str"),
        "crm_used": ("online_presence_tools", "crm_used", "str"),
        "contacts": ("online_presence_tools", "number_of_contacts", "number"),
        "number_of_contacts": ("online_presence_tools", "number_of_contacts", "number"),
        "contenus_existants": ("resources_content_inspirations", "existing_content", "list"),
        "documents": ("resources_content_inspirations", "documents_to_analyze", "list"),
        "concurrents": ("resources_content_inspirations", "competitors_or_inspirations", "list"),
        "inspirations": ("resources_content_inspirations", "competitors_or_inspirations", "list"),
        "resultats_precedents": ("resources_content_inspirations", "previous_marketing_results", "str"),
        "restrictions": ("resources_content_inspirations", "absolute_restrictions", "list"),
        "contraintes": ("resources_content_inspirations", "absolute_restrictions", "list"),
    }

    target = aliases.get(normalized_key)
    if not target:
        return False

    section_path, field, kind = target
    container: Dict[str, Any] = data
    for part in section_path.split("."):
        container = container.setdefault(part, {})

    if kind == "list":
        existing = container.get(field, [])
        if not isinstance(existing, list):
            existing = []
        container[field] = existing + split_cli_values(value)
    elif kind == "bool":
        container[field] = parse_bool_from_text(value)
    elif kind == "number":
        container[field] = parse_number_from_text(value)
    else:
        container[field] = value
    return True


def brief_from_free_text(text: str, source_label: str = "CLI") -> Dict[str, Any]:
    """Transforme un brief libre saisi en CLI en structure SparkOne exploitable.

    Ce n'est pas un entraînement du modèle : c'est une normalisation d'entrée.
    Les agents gardent le texte brut dans le brief pour analyser les zones non mappées.
    """
    data = deepcopy(BRIEF_TEMPLATE)
    raw_text = text.strip()
    parsed_keys: List[str] = []
    unmapped_lines: List[str] = []

    for line in raw_text.splitlines():
        clean_line = line.strip(" -•\t")
        if not clean_line or ":" not in clean_line:
            if clean_line:
                unmapped_lines.append(clean_line)
            continue
        key, value = clean_line.split(":", 1)
        if apply_cli_field(data, key, value):
            parsed_keys.append(key.strip())
        else:
            unmapped_lines.append(clean_line)

    # Heuristiques minimales si le prompt est totalement libre.
    if not data["brand_identity"]["brand_name"]:
        name_match = re.search(r"(?:entreprise|marque|soci[eé]t[eé]|client|nom)\s+(?:s'appelle|est|:)?\s*([A-ZÀ-Ÿ][\wÀ-ÿ '&-]{2,60})", raw_text, flags=re.IGNORECASE)
        if name_match:
            data["brand_identity"]["brand_name"] = name_match.group(1).strip(" .,")
    if not data["brand_identity"]["main_activity"]:
        activity_match = re.search(r"(?:activit[eé]|secteur|m[eé]tier)\s*(?:est|:)?\s*([^\.\n]{8,180})", raw_text, flags=re.IGNORECASE)
        if activity_match:
            data["brand_identity"]["main_activity"] = activity_match.group(1).strip(" .,")
    if not data["marketing_business_goals"]["main_product_or_service"]:
        offer_match = re.search(r"^\s*(?:offre|service|produit)(?:\s+principal\w*)?\s*(?:est|:)\s*([^\.\n]{8,180})", raw_text, flags=re.IGNORECASE | re.MULTILINE)
        if offer_match:
            data["marketing_business_goals"]["main_product_or_service"] = offer_match.group(1).strip(" .,")
    if not data["marketing_business_goals"]["three_month_goals"]:
        goal_match = re.search(r"^\s*(?:objectif|objectifs|but)\s*(?:est|:)\s*([^\.\n]{8,220})", raw_text, flags=re.IGNORECASE | re.MULTILINE)
        if goal_match:
            data["marketing_business_goals"]["three_month_goals"] = [goal_match.group(1).strip(" .,")]

    data["resources_content_inspirations"]["documents_to_analyze"].append({
        "type": "raw_cli_brief",
        "source": source_label,
        "content_preview": raw_text[:12000],
    })
    if unmapped_lines:
        data["resources_content_inspirations"]["lessons_learned"] = (
            "Éléments du prompt libre non mappés automatiquement : " + " | ".join(unmapped_lines[:12])
        )
    data["cli_input_metadata"] = {
        "source": source_label,
        "parsed_fields": parsed_keys,
        "unmapped_line_count": len(unmapped_lines),
        "normalization_mode": "free_text_to_sparkone_schema",
    }
    return normalize_brief(data)


def read_interactive_brief() -> str:
    print("\nSaisie libre du brief client SparkOne")
    print("Colle ou écris ton brief. Termine par une ligne contenant uniquement : FIN")
    print("Exemple : Nom: Atelier Nova | Activité: ... | Objectifs: ...")
    lines: List[str] = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line.strip().upper() == "FIN":
            break
        lines.append(line)
    text = "\n".join(lines).strip()
    if not text:
        raise SystemExit("Brief CLI vide. Relance avec --brief-text ou --interactive-brief.")
    return text




def ask_question(label: str, required: bool = False, default: str = "") -> str:
    """Pose une question CLI simple et retourne la réponse brute."""
    suffix = ""
    if default:
        suffix = f" [{default}]"
    while True:
        answer = input(f"{label}{suffix}\n> ").strip()
        if not answer and default:
            answer = default
        if answer or not required:
            return answer
        print("Réponse obligatoire pour continuer.")


def ask_list_question(label: str) -> List[str]:
    """Pose une question dont la réponse peut être séparée par ; ou , ."""
    return split_cli_values(ask_question(label))


def normalize_priority_objective(value: str) -> str:
    text = (value or "").strip().lower()
    if any(word in text for word in ["lead", "prospect", "demande", "devis"]):
        return "lead_generation"
    if any(word in text for word in ["conversion", "vente", "achat"]):
        return "direct_conversion"
    if any(word in text for word in ["notoriete", "notoriété", "visibilite", "visibilité"]):
        return "awareness"
    if any(word in text for word in ["engagement", "communaute", "communauté"]):
        return "engagement"
    return "other"


def normalize_offer_type(value: str) -> str:
    text = (value or "").strip().lower()
    if "hybrid" in text or "hybride" in text:
        return "hybrid"
    if "produit" in text:
        return "product"
    if "service" in text:
        return "service"
    return "service"


def normalize_offer_stage(value: str) -> str:
    text = (value or "").strip().lower()
    if "matur" in text:
        return "maturity"
    if "croissance" in text or "growth" in text:
        return "growth"
    return "launch"


def normalize_development_stage(value: str) -> str:
    text = (value or "").strip().lower()
    if "scale" in text:
        return "scale_up"
    if "march" in text or "valid" in text:
        return "market_validated"
    if "mvp" in text:
        return "mvp"
    if "concept" in text:
        return "concept"
    return "idea"


def read_questionnaire_brief() -> Dict[str, Any]:
    """Questionnaire CLI basé sur le document 'Brief Client Initial Complet - GleamGen'."""
    print("\nSparkOne Advanced — Questionnaire brief client complet GleamGen")
    print("Réponds aux questions. Tu peux laisser vide si l'information est inconnue.")
    print("Pour les listes, sépare les éléments par ; ou , .")

    brief = deepcopy(BRIEF_TEMPLATE)
    qa_log: List[Dict[str, str]] = []

    def q(label: str, path: str = "", required: bool = False, default: str = "") -> str:
        answer = ask_question(label, required=required, default=default)
        qa_log.append({"question": label, "answer": answer})
        if path:
            set_nested(brief, path, answer)
        return answer

    def q_list(label: str, path: str = "") -> List[str]:
        answer = ask_question(label)
        qa_log.append({"question": label, "answer": answer})
        values = split_cli_values(answer)
        if path:
            set_nested(brief, path, values)
        return values

    print("\n1. Identité de la marque")
    q("Quel est le nom complet de votre marque ?", "brand_identity.brand_name", required=True)
    q("Quel est votre site web actuel (si disponible) ?", "brand_identity.website")
    q("Avez-vous un slogan ? Si oui, lequel ?", "brand_identity.slogan")
    q("Quelle est votre activité principale (produits/services proposés) ?", "brand_identity.main_activity")
    q("Depuis combien de temps votre entreprise existe-t-elle ?", "brand_identity.company_age")

    print("\n2. Statut du projet")
    launched_raw = q("Votre entreprise est-elle encore au stade de projet ou déjà en activité ?")
    brief["project_status"]["is_launched"] = parse_bool_from_text(launched_raw, default=("activ" in launched_raw.lower()))
    q("Si elle est active, depuis quelle date et quelles grandes étapes avez-vous franchies ?", "project_status.launch_date")
    milestones = split_cli_values(get_nested(brief, "project_status.launch_date", ""))
    if len(milestones) > 1:
        brief["project_status"]["launch_date"] = milestones[0]
        brief["project_status"]["milestones"] = milestones[1:]
    else:
        q_list("Listez les grandes étapes franchies, si applicable.", "project_status.milestones")
    launch_planned = q("Si c'est un projet en cours de création, quelle est la date envisagée pour le lancement ?")
    if launch_planned and not brief["project_status"].get("launch_date"):
        brief["project_status"]["launch_date"] = launch_planned

    print("\n3. Stade de développement")
    stage_raw = q("À quel stade de développement êtes-vous actuellement ? (idée/concept, MVP, produit viable sur le marché, scale-up)")
    brief["development_stage"]["stage"] = normalize_development_stage(stage_raw)
    pmf_raw = q("Avez-vous validé l’adéquation produit-marché ?")
    brief["development_stage"]["product_market_fit_validated"] = parse_bool_from_text(pmf_raw)
    q_list("Disposez-vous déjà de retours utilisateurs ou clients ? Si oui, lesquels ?", "development_stage.customer_feedback")

    # print("\n4. Statut juridique")
    # q("Quelle est la forme juridique actuelle ou envisagée de votre entreprise ?", "legal_status.legal_form")
    # founders_raw = q("Combien de fondateurs ou d'associés comptez-vous ?")
    # brief["legal_status"]["number_of_founders"] = parse_number_from_text(founders_raw, default=0)
    # q("Quelle est la répartition du capital ?", "legal_status.capital_distribution")

    print("\n5. Objectifs marketing & business")
    q_list("Quels sont vos objectifs prioritaires à atteindre dans les 3 prochains mois ?", "marketing_business_goals.three_month_goals")
    q("Quel est votre produit ou service phare à promouvoir principalement ?", "marketing_business_goals.main_product_or_service")
    q("Quel ciblage géographique souhaitez-vous atteindre ?", "marketing_business_goals.targeting.geographic")
    q("Quel ciblage démographique souhaitez-vous atteindre ?", "marketing_business_goals.targeting.demographic")
    q("Quel secteur souhaitez-vous cibler ?", "marketing_business_goals.targeting.sector")
    q("Quelle niche spécifique souhaitez-vous atteindre ?", "marketing_business_goals.targeting.niche")
    priority_raw = q("Souhaitez-vous privilégier la génération de leads, la conversion directe, la notoriété, l'engagement ou autre chose ?")
    brief["marketing_business_goals"]["priority_objective"] = normalize_priority_objective(priority_raw)

    print("\n6. Offres et propositions de valeur")
    offer_type_raw = q("Quel type d'offres proposez-vous principalement (produits, services, hybrides) ?")
    brief["offers_value_proposition"]["offer_type"] = normalize_offer_type(offer_type_raw)
    offer_stage_raw = q("À quelle phase de vie sont vos offres principales (lancement, croissance, maturité) ?")
    brief["offers_value_proposition"]["offer_lifecycle_stage"] = normalize_offer_stage(offer_stage_raw)
    q("Quelle est votre proposition de valeur différenciante sur le marché ?", "offers_value_proposition.differentiating_value_proposition")
    price_raw = q("Quel est le prix moyen de votre offre principale ?")
    brief["offers_value_proposition"]["average_price"] = parse_number_from_text(price_raw, default=0)
    q("Quelles sont vos marges bénéficiaires moyennes ?", "offers_value_proposition.average_margin")

    print("\n7. Objectifs financiers")
    ca1_raw = q("Quel chiffre d'affaires visez-vous à court terme (1 an) ?")
    brief["financial_goals"]["one_year_revenue_target"] = parse_number_from_text(ca1_raw, default=0)
    ca35_raw = q("Quel chiffre d'affaires visez-vous à moyen terme (3-5 ans) ?")
    # brief["financial_goals"]["three_to_five_year_revenue_target"] = parse_number_from_text(ca35_raw, default=0)
    # breakeven_raw = q("Avez-vous estimé votre seuil de rentabilité ?")
    # brief["financial_goals"]["break_even_estimated"] = parse_bool_from_text(breakeven_raw)
    # q("À quelle échéance prévoyez-vous d'atteindre le seuil de rentabilité ?", "financial_goals.break_even_deadline")
    # monthly_budget_raw = q("Quel est votre budget marketing mensuel ?")
    # monthly_budget = parse_number_from_text(monthly_budget_raw, default=0)
    # brief["financial_goals"]["monthly_marketing_budget"] = monthly_budget
    # annual_budget_raw = q("Quel est votre budget marketing annuel ?")
    # annual_budget = parse_number_from_text(annual_budget_raw, default=0)
    # brief["financial_goals"]["annual_marketing_budget"] = annual_budget if annual_budget else monthly_budget * 12
    # fundraising_raw = q("Avez-vous réalisé ou prévoyez-vous de réaliser une levée de fonds ?")
    # brief["financial_goals"]["fundraising_planned"] = parse_bool_from_text(fundraising_raw)
    # fundraising_amount_raw = q("Quel montant recherchez-vous pour la levée de fonds ?")
    # brief["financial_goals"]["fundraising_amount"] = parse_number_from_text(fundraising_amount_raw, default=0)
    # q("Pour quelles finalités recherchez-vous cette levée de fonds ?", "financial_goals.fundraising_purpose")
    # personal_raw = q("Quels sont vos apports personnels ?")
    # brief["financial_goals"]["starting_funds"]["personal_contribution"] = parse_number_from_text(personal_raw, default=0)
    # capital_raw = q("Quel est votre capital initial ?")
    # brief["financial_goals"]["starting_funds"]["initial_capital"] = parse_number_from_text(capital_raw, default=0)
    # loans_raw = q("Quel est le montant des prêts ?")
    # brief["financial_goals"]["starting_funds"]["loans"] = parse_number_from_text(loans_raw, default=0)
    # grants_raw = q("Quel est le montant des subventions ?")
    # brief["financial_goals"]["starting_funds"]["grants"] = parse_number_from_text(grants_raw, default=0)

    print("\n8. Cibles & Personas")
    q_list("Qui sont vos profils clients idéaux ? (âge, métier, localisation, revenus, intérêts, etc.)", "targets_personas.ideal_customer_profiles")
    q_list("Quels problèmes spécifiques votre produit/service résout-il pour vos clients ?", "targets_personas.problems_solved")
    q_list("Quelles sont les motivations principales de vos clients pour acheter chez vous ?", "targets_personas.buying_motivations")
    q_list("Identifiez-vous plusieurs cibles distinctes ? Si oui, lesquelles ?", "targets_personas.distinct_targets")

    print("\n9. Ton, Style & Branding")
    q("Quel ton souhaitez-vous utiliser pour vos communications ?", "tone_style_branding.communication_tone")
    # visual_raw = q("Avez-vous une charte graphique existante ?")
    # brief["tone_style_branding"]["visual_identity_available"] = parse_bool_from_text(visual_raw)
    # q_list("Quelles sont vos couleurs de marque ?", "tone_style_branding.colors")
    # q_list("Quelles sont vos typographies ?", "tone_style_branding.typographies")
    # logo_raw = q("Avez-vous un logo disponible ?")
    # brief["tone_style_branding"]["logo_available"] = parse_bool_from_text(logo_raw)
    q_list("Quels sont les mots-clés que vous souhaitez absolument intégrer dans vos contenus ?", "tone_style_branding.mandatory_keywords")
    q_list("Y a-t-il des mots-clés ou expressions à éviter impérativement ?", "tone_style_branding.forbidden_keywords")

    print("\n10. Présence en ligne & Outils")
    q_list("Quels canaux utilisez-vous actuellement ?", "online_presence_tools.channels_used")
    email_raw = q("Disposez-vous d'une base email existante ?")
    brief["online_presence_tools"]["email_database_available"] = parse_bool_from_text(email_raw)
    q("Disposez-vous d'un CRM existant ? Si oui, lequel ?", "online_presence_tools.crm_used")
    contacts_raw = q("Combien de contacts environ contient votre base email ou CRM ?")
    brief["online_presence_tools"]["number_of_contacts"] = parse_number_from_text(contacts_raw, default=0)
    q_list("Quels outils marketing et analytics utilisez-vous actuellement ?", "online_presence_tools.marketing_analytics_tools")

    # print("\n11. Ressources, contenu & Inspirations")
    # q_list("Disposez-vous de contenus existants réutilisables ?", "resources_content_inspirations.existing_content")
    # q_list("Avez-vous des fichiers ou documents spécifiques à analyser ?", "resources_content_inspirations.documents_to_analyze")
    # q_list("Y a-t-il des marques, concurrents ou inspirations à prendre comme référence ?", "resources_content_inspirations.competitors_or_inspirations")
    # q("Quels ont été vos résultats antérieurs en marketing digital ?", "resources_content_inspirations.previous_marketing_results")
    # q("Quels enseignements en avez-vous tirés ?", "resources_content_inspirations.lessons_learned")
    # q_list("Y a-t-il des interdits absolus ou éléments à éviter impérativement dans notre collaboration ?", "resources_content_inspirations.absolute_restrictions")

    brief["questionnaire_metadata"] = {
        "source": "Brief Client Initial Complet - GleamGen",
        "mode": "questionnaire_cli",
        "question_count": len(qa_log),
        "qa_log": qa_log,
    }
    return normalize_brief(brief)


def set_nested(data: Dict[str, Any], dotted: str, value: Any) -> None:
    current: Dict[str, Any] = data
    parts = dotted.split(".")
    for part in parts[:-1]:
        current = current.setdefault(part, {})
    current[parts[-1]] = value

def save_cli_brief(text: str, output_hint: str = "cli") -> Path:
    brief = brief_from_free_text(text, source_label=output_hint)
    return save_generated_brief(brief)


def save_generated_brief(brief: Dict[str, Any], prefix: str = "") -> Path:
    """Sauvegarde un brief généré par le CLI avec un nom Windows-safe."""
    brand_name = str(get_nested(brief, "brand_identity.brand_name", "client-cli") or "client-cli")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    safe_slug = slugify(brand_name)[:60].strip("-") or "client-cli"
    prefix_part = f"{slugify(prefix)[:24]}-" if prefix else ""
    CLI_BRIEFS_DIR.mkdir(parents=True, exist_ok=True)
    path = CLI_BRIEFS_DIR / f"{stamp}-{prefix_part}{safe_slug}.json"
    save_json(path, brief)
    return path


# ---------------------------------------------------------------------------
# Document import helpers
# ---------------------------------------------------------------------------

SUPPORTED_DOCUMENT_EXTENSIONS = {".json", ".md", ".txt", ".pdf"}


def read_text_document(path: Path) -> str:
    """Lit un document texte/Markdown avec tolérance d'encodage."""
    return path.read_text(encoding="utf-8", errors="ignore").strip()


def read_json_document(path: Path) -> Any:
    """Lit un document JSON client."""
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def read_pdf_document(path: Path) -> str:
    """Extrait le texte d'un PDF contenant du texte sélectionnable.

    Pour les PDF scannés sous forme d'image, aucun OCR n'est lancé afin de
    conserver un prototype stable et léger.
    """
    try:
        import pdfplumber
    except ImportError as exc:
        raise SystemExit(
            "pdfplumber est requis pour lire les PDF. "
            "Ajoute `pdfplumber>=0.11.4` dans requirements.txt puis relance l'installation."
        ) from exc

    pages_text: List[str] = []
    with pdfplumber.open(str(path)) as pdf:
        for index, page in enumerate(pdf.pages, start=1):
            page_text = (page.extract_text() or "").strip()
            if page_text:
                pages_text.append(f"\n--- Page {index} ---\n{page_text}")

    return "\n".join(pages_text).strip()


def load_client_document(path_text: str) -> Dict[str, Any]:
    """Charge un fichier client .json, .md, .txt ou .pdf depuis la CLI."""
    path = resolve_path(path_text)

    if not path.exists():
        raise SystemExit(f"Fichier documentaire client introuvable : {path}")
    if not path.is_file():
        raise SystemExit(f"Le chemin fourni n'est pas un fichier : {path}")

    extension = path.suffix.lower()
    if extension not in SUPPORTED_DOCUMENT_EXTENSIONS:
        raise SystemExit(
            f"Extension non supportée : {extension}. "
            f"Extensions acceptées : {', '.join(sorted(SUPPORTED_DOCUMENT_EXTENSIONS))}"
        )

    raw_json: Any = None
    if extension == ".json":
        raw_json = read_json_document(path)
        raw_text = json.dumps(raw_json, ensure_ascii=False, indent=2)
        document_type = "json"
    elif extension in {".md", ".txt"}:
        raw_text = read_text_document(path)
        document_type = extension.replace(".", "")
    elif extension == ".pdf":
        raw_text = read_pdf_document(path)
        document_type = "pdf"
    else:
        raise SystemExit(f"Extension non gérée : {extension}")

    if not str(raw_text).strip():
        raise SystemExit(
            f"Aucun texte exploitable n'a été trouvé dans : {path}. "
            "Si c'est un PDF scanné, exporte-le en texte ou utilise un PDF avec texte sélectionnable."
        )

    return {
        "source_path": str(path),
        "source_name": path.name,
        "document_type": document_type,
        "raw_text": raw_text,
        "raw_json": raw_json,
        "char_count": len(raw_text),
    }


def looks_like_sparkone_brief(data: Any) -> bool:
    """Détecte si un JSON ressemble déjà au schéma SparkOne Advanced."""
    if not isinstance(data, dict):
        return False

    expected_sections = {
        "brand_identity",
        "project_status",
        "development_stage",
        "marketing_business_goals",
        "offers_value_proposition",
        "targets_personas",
        "tone_style_branding",
        "online_presence_tools",
    }
    return len(expected_sections.intersection(set(data.keys()))) >= 4


def document_to_free_brief_text(document: Dict[str, Any]) -> str:
    """Transforme un document brut en brief libre normalisable par SparkOne."""
    return f"""
SOURCE DOCUMENTAIRE CLIENT
Nom du fichier : {document["source_name"]}
Type de fichier : {document["document_type"]}
Chemin source : {document["source_path"]}

CONSIGNES DE NORMALISATION
- Extraire uniquement les informations présentes dans le document.
- Ne pas inventer les informations absentes.
- Si une information est absente, écrire "non renseigné dans le document".
- Conserver les formulations importantes du client.
- Distinguer les faits du document des hypothèses à valider.
- Respecter les limites SparkOne : aucune publication automatique, aucune promesse de résultat garanti.

CONTENU DU DOCUMENT
{document["raw_text"]}
""".strip()


def save_imported_document_brief(brief: Dict[str, Any], source_name: str) -> Path:
    """Sauvegarde un brief importé depuis document dans data/imported_briefs."""
    imported_dir = DATA_DIR / "imported_briefs"
    imported_dir.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    safe_source = slugify(Path(source_name).stem)[:60] or "document-client"
    brand_name = str(get_nested(brief, "brand_identity.brand_name", "") or "")
    brand_part = slugify(brand_name)[:40] if brand_name else "client"
    path = imported_dir / f"{stamp}-{brand_part}-{safe_source}.json"

    save_json(path, brief)
    return path

def deep_merge(default: Dict[str, Any], incoming: Dict[str, Any]) -> Dict[str, Any]:
    result = deepcopy(default)
    for key, value in incoming.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def normalize_brief(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Transforme un brief complet ou ancien format vers la structure avancée."""
    # Compatibilité avec l'ancien brief SparkOne plat.
    if "nom_entreprise" in raw or "secteur_activite" in raw:
        converted = deepcopy(BRIEF_TEMPLATE)
        converted["brand_identity"]["brand_name"] = raw.get("nom_entreprise", "")
        converted["brand_identity"]["website"] = raw.get("site_web", "")
        converted["brand_identity"]["main_activity"] = raw.get("secteur_activite", "")
        converted["marketing_business_goals"]["main_product_or_service"] = raw.get("offre_principale", "")
        converted["marketing_business_goals"]["three_month_goals"] = raw.get("objectifs_marketing", []) or []
        converted["marketing_business_goals"]["targeting"]["demographic"] = raw.get("cible", "")
        converted["targets_personas"]["problems_solved"] = raw.get("difficultes_actuelles", []) or []
        converted["tone_style_branding"]["communication_tone"] = raw.get("ton_marque_souhaite", "")
        converted["resources_content_inspirations"]["absolute_restrictions"] = raw.get("contraintes_eventuelles", []) or []
        socials = raw.get("reseaux_sociaux", {}) or {}
        converted["online_presence_tools"]["channels_used"] = [
            f"{name}: {url}" for name, url in socials.items() if url
        ]
        return converted

    normalized = deep_merge(BRIEF_TEMPLATE, raw)
    # Conserve les sections inconnues si le client en ajoute.
    for key, value in raw.items():
        if key not in normalized:
            normalized[key] = value
    return normalized


def get_nested(data: Dict[str, Any], dotted: str, default: Any = "") -> Any:
    value: Any = data
    for part in dotted.split("."):
        if not isinstance(value, dict):
            return default
        value = value.get(part, default)
    return value


def extract_json_from_text(text: Any, fallback: Any = None) -> Any:
    if isinstance(text, (dict, list)):
        return text
    if text is None:
        return fallback if fallback is not None else {}
    raw = str(text).strip()
    if not raw:
        return fallback if fallback is not None else {}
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
    return fallback if fallback is not None else {"raw": raw}


def decision_from_score(score: int) -> Dict[str, Any]:
    if score < 50:
        return {
            "strategy_launch_status": "NEEDS_MORE_INFORMATION",
            "can_launch_strategy": False,
            "message": "Brief trop incomplet : demander des informations avant de produire une stratégie marketing.",
        }
    if score <= 75:
        return {
            "strategy_launch_status": "AUTHORIZED_WITH_ASSUMPTIONS",
            "can_launch_strategy": True,
            "message": "Lancement autorisé, mais les hypothèses et limites doivent être explicites.",
        }
    return {
        "strategy_launch_status": "NORMAL_LAUNCH",
        "can_launch_strategy": True,
        "message": "Brief suffisamment complet pour lancer les crews spécialisés.",
    }


def build_llm() -> Any:
    try:
        from crewai import LLM
    except ImportError as exc:
        raise SystemExit("CrewAI est manquant. Installe : pip install -r requirements.txt") from exc

    model = os.getenv("OLLAMA_MODEL", "ollama/llama3.1:8b")
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    temperature = float(os.getenv("OLLAMA_TEMPERATURE", "0.25"))
    api_key = os.getenv("OLLAMA_API_KEY", "").strip()

    kwargs: Dict[str, Any] = {"model": model, "base_url": base_url, "temperature": temperature}
    if api_key:
        kwargs["api_key"] = api_key
    return LLM(**kwargs)


def load_runtime_context(brief: Dict[str, Any]) -> Dict[str, Any]:
    limits = load_yaml(CONFIG_DIR / "sparkone_limits.yaml")
    validation_rules = load_yaml(CONFIG_DIR / "validation_rules.yaml")
    crews_config = load_yaml(CONFIG_DIR / "crews.yaml")
    web_search_rules = load_yaml(CONFIG_DIR / "web_search_rules.yaml") if (CONFIG_DIR / "web_search_rules.yaml").exists() else {}
    forbidden_claims = json.loads((DATA_DIR / "forbidden_claims.json").read_text(encoding="utf-8"))
    return {
        "brief": brief,
        "limits": limits,
        "validation_rules": validation_rules,
        "crews_config": crews_config,
        "web_search_rules": web_search_rules,
        "web_research": {},
        "forbidden_claims": forbidden_claims,
        "brand_rules_markdown": (DATA_DIR / "brand_rules_example.md").read_text(encoding="utf-8"),
    }


def flatten_crew_outputs(crew_bundle: Dict[str, Any]) -> Dict[str, Any]:
    parsed = crew_bundle.get("parsed_outputs", {}) or {}
    raw = crew_bundle.get("raw_outputs", {}) or {}
    merged = {}
    for key in set(parsed) | set(raw):
        value = parsed.get(key)
        if value in (None, {}, [], ""):
            value = raw.get(key)
        merged[key] = value
    return merged


def consolidate_with_project_manager(
    brief: Dict[str, Any],
    brief_outputs: Dict[str, Any],
    marketing_outputs: Dict[str, Any],
    business_outputs: Dict[str, Any],
    strategy_decision: Dict[str, Any],
    web_research: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Consolidation déterministe par le Chef de Projet IA.

    La consolidation finale reste volontairement déterministe côté Python pour
    garantir un rapport exploitable même si une sortie LLM n'est pas un JSON parfait.
    Le Chef de Projet IA reçoit ensuite cette consolidation dans le crew QA.
    """
    context_synthesis = brief_outputs.get("client_context_synthesis", {}) or {}
    brief_analysis = brief_outputs.get("brief_intake_analysis", {}) or {}
    sparkmemory = brief_outputs.get("sparkmemory_build", {}) or {}

    market = marketing_outputs.get("market_analysis", {}) or {}
    seo = marketing_outputs.get("seo_strategy", {}) or {}
    copy = marketing_outputs.get("copywriting_positioning", {}) or {}
    social = marketing_outputs.get("social_content_plan", {}) or {}

    business_model = business_outputs.get("business_model_analysis", {}) or {}
    offer_maturity = business_outputs.get("offer_maturity_analysis", {}) or {}
    web_research = web_research or build_disabled_web_research()

    assumptions = []
    assumptions.extend(context_synthesis.get("working_assumptions", []) if isinstance(context_synthesis, dict) else [])
    assumptions.extend(brief_analysis.get("priority_clarification_questions", [])[:3] if isinstance(brief_analysis, dict) else [])

    report = {
        "metadata": {
            "generated_at": utc_now_iso(),
            "system_name": "SparkOne Advanced Crew — Briefing, Strategy & Validation System",
            "status": "WAITING_APPROVAL",
            "human_validation_required": True,
            "external_actions_executed": False,
            "web_search_enabled": bool(web_research.get("enabled")),
            "web_source_count": len(web_research.get("sources", []) or []),
        },
        "brief_quality": brief_analysis,
        "strategy_decision": strategy_decision,
        "company_understanding": context_synthesis,
        "sparkmemory": sparkmemory,
        "web_research": web_research,
        "data_sources": {
            "brief_client": True,
            "sparkmemory_simulated": True,
            "web_search": bool(web_research.get("enabled")),
            "web_source_count": len(web_research.get("sources", []) or []),
        },
        "business_viability": {
            "business_model_analysis": business_model,
            "offer_maturity_analysis": offer_maturity,
        },
        "marketing_strategy": {
            "market_analysis": market,
            "seo_strategy": seo,
            "copywriting_positioning": copy,
            "social_content_plan": social,
        },
        "executive_summary": {
            "client": get_nested(brief, "brand_identity.brand_name", "Client non renseigné"),
            "project_stage": get_nested(brief, "development_stage.stage", "Non renseigné"),
            "priority_objective": get_nested(brief, "marketing_business_goals.priority_objective", "other"),
            "summary": context_synthesis.get("company_summary", "Synthèse non disponible.") if isinstance(context_synthesis, dict) else "Synthèse non disponible.",
            "confidence_level": "élevé" if strategy_decision["strategy_launch_status"] == "NORMAL_LAUNCH" else "moyen" if strategy_decision["can_launch_strategy"] else "faible",
        },
        "marketing_priorities": derive_marketing_priorities(seo, copy, social, strategy_decision),
        "thirty_day_action_plan": build_30_day_plan(seo, copy, social, strategy_decision),
        "working_assumptions": assumptions,
        "analysis_limits": [
            "Analyse basée principalement sur le brief client fourni.",
            "Les données issues du web sont des compléments à valider, pas des vérités absolues.",
            "Aucune publication, campagne Ads, connexion CRM ou action externe n'a été exécutée.",
            "Les recommandations doivent être validées par un humain avant usage.",
            "SparkOne reste une offre d'activation : pas d'audit concurrentiel lourd, pas de garantie de performance.",
        ],
        "next_steps": [
            "Valider les hypothèses manquantes avec le client.",
            "Relire les messages et contenus proposés avec un humain GleamGen.",
            "Choisir les actions 30 jours les plus simples à exécuter.",
            "Transformer uniquement les éléments validés en livrables opérationnels.",
        ],
    }
    return report


def derive_marketing_priorities(seo: Any, copy: Any, social: Any, decision: Dict[str, Any]) -> List[str]:
    if not decision.get("can_launch_strategy"):
        return ["Compléter le brief client avant de produire des recommandations marketing détaillées."]
    priorities = [
        "Clarifier l'offre principale et la proposition de valeur.",
        "Structurer une première présence web cohérente avec les mots-clés prioritaires.",
        "Préparer des contenus sociaux simples, validables et réalistes sur deux semaines.",
    ]
    if isinstance(seo, dict) and seo.get("thirty_day_seo_priority"):
        priorities.append(str(seo["thirty_day_seo_priority"]))
    if isinstance(copy, dict) and copy.get("main_message"):
        priorities.append("Stabiliser le message principal avant diffusion : " + str(copy["main_message"])[:180])
    return priorities[:6]


def build_30_day_plan(seo: Any, copy: Any, social: Any, decision: Dict[str, Any]) -> Dict[str, List[str]]:
    if not decision.get("can_launch_strategy"):
        return {
            "week_1": ["Compléter le brief client et lever les contradictions majeures."],
            "week_2": ["Valider les cibles, l'offre, le budget et les contraintes."],
            "week_3": ["Relancer SparkOne Advanced avec un brief enrichi."],
            "week_4": ["Préparer la validation humaine du dossier corrigé."],
        }
    week_1 = ["Valider la proposition de valeur, le ton de marque et les interdits."]
    week_2 = ["Créer ou améliorer les pages prioritaires et les messages de base."]
    week_3 = ["Produire les premiers contenus sociaux à partir des piliers éditoriaux."]
    week_4 = ["Mesurer les premiers retours qualitatifs et préparer les ajustements."]

    if isinstance(seo, dict):
        pages = seo.get("recommended_pages", [])[:2]
        if pages:
            week_2.append("Prioriser les pages : " + ", ".join(map(str, pages)))
    if isinstance(social, dict):
        pillars = social.get("content_pillars", [])[:3]
        if pillars:
            week_3.append("Tester les piliers : " + ", ".join(map(str, pillars)))
    if isinstance(copy, dict) and copy.get("hero_headline"):
        week_1.append("Tester l'accroche héro : " + str(copy["hero_headline"])[:160])

    return {"week_1": week_1, "week_2": week_2, "week_3": week_3, "week_4": week_4}


def render_list(values: Any) -> str:
    if not values:
        return "- Non renseigné"
    if isinstance(values, dict):
        return "\n".join([f"- **{k} :** {v}" for k, v in values.items()])
    if isinstance(values, list):
        return "\n".join([f"- {v}" for v in values]) if values else "- Non renseigné"
    return f"- {values}"


def render_json_block(value: Any) -> str:
    return "```json\n" + json.dumps(value, ensure_ascii=False, indent=2) + "\n```"


def render_markdown(final_report: Dict[str, Any], qa_outputs: Dict[str, Any], human_validation: Dict[str, Any]) -> str:
    brief_quality = final_report.get("brief_quality", {}) or {}
    company = final_report.get("company_understanding", {}) or {}
    business = final_report.get("business_viability", {}) or {}
    marketing = final_report.get("marketing_strategy", {}) or {}
    market = marketing.get("market_analysis", {}) or {}
    seo = marketing.get("seo_strategy", {}) or {}
    copy = marketing.get("copywriting_positioning", {}) or {}
    social = marketing.get("social_content_plan", {}) or {}
    web_research = final_report.get("web_research", {}) or {}
    qa = qa_outputs.get("brand_guardian_qa", {}) or {}
    feasibility = qa_outputs.get("feasibility_check", {}) or {}

    md = [
        "# Rapport SparkOne Advanced — Activation & Structuration Marketing",
        "",
        f"_Généré le : {final_report.get('metadata', {}).get('generated_at', utc_now_iso())}_",
        "",
        "> Ce rapport est un brouillon généré par IA. Aucun contenu n'est publiable sans validation humaine. Le statut initial reste `WAITING_APPROVAL`.",
        "",
        "## 1. Résumé exécutif",
        "",
        render_json_block(final_report.get("executive_summary", {})),
        "",
        "## 2. Qualité du brief client - Score de complétude",
        "",
        f"- **Score de complétude :** {brief_quality.get('brief_completion_score', 'Non renseigné')}/100",
        f"- **Décision stratégique :** {final_report.get('strategy_decision', {}).get('strategy_launch_status', 'Non renseigné')}",
        "",
        "### Informations manquantes",
        render_list(brief_quality.get("incomplete_sections", [])),
        "",
        "### Questions prioritaires",
        render_list(brief_quality.get("priority_clarification_questions", [])),
        "",
        "### Hypothèses de travail",
        render_list(final_report.get("working_assumptions", [])),
        "",
        "## 3. Compréhension de l’entreprise",
        "",
        render_json_block(company),
        "",
        "## 4. Lecture business simplifiée",
        "",
        render_json_block(business),
        "",
        "## 5. Recherche web contrôlée",
        "",
        render_json_block({
            "enabled": web_research.get("enabled", False),
            "status": web_research.get("status", "disabled"),
            "source_count": len(web_research.get("sources", []) or []),
            "queries": web_research.get("queries", []),
            "sources": web_research.get("sources", [])[:10],
            "usage_rules": web_research.get("agent_usage_rules", []),
        }),
        "",
        "## 6. Analyse marché simplifiée",
        "",
        render_json_block(market),
        "",
        "## 7. Mini-SWOT",
        "",
        render_json_block(market.get("mini_swot", {}) if isinstance(market, dict) else {}),
        "",
        "## 8. Positionnement recommandé",
        "",
        render_json_block(copy),
        "",
        "## 9. Recommandations SEO initiales",
        "",
        render_json_block(seo),
        "",
        "## 10. Stratégie de contenu social",
        "",
        render_json_block(social),
        "",
        "## 11. Plan d’action 30 jours",
        "",
        render_json_block(final_report.get("thirty_day_action_plan", {})),
        "",
        "## 12. Contrôle qualité IA",
        "",
        render_json_block({"brand_guardian_qa": qa, "feasibility_check": feasibility}),
        "",
        "## 13. Validation humaine",
        "",
        render_json_block(human_validation),
        "",
        "## 14. Limites de l’analyse",
        "",
        render_list(final_report.get("analysis_limits", [])),
        "",
        "## 15. Prochaines étapes",
        "",
        render_list(final_report.get("next_steps", [])),
        "",
    ]
    return "\n".join(md)


# ---------------------------------------------------------------------------
# PDF export helpers
# ---------------------------------------------------------------------------

PDF_EXPORT_CSS = """
body {
    font-family: "Segoe UI", Arial, sans-serif;
    color: #1f2933;
    line-height: 1.55;
    font-size: 11pt;
    margin: 0;
}

.report-container {
    max-width: 900px;
    margin: 0 auto;
    padding: 32px 42px;
}

h1 {
    font-size: 26px;
    color: #102a43;
    border-bottom: 3px solid #c8a95d;
    padding-bottom: 12px;
    margin-bottom: 28px;
}

h2 {
    font-size: 18px;
    color: #243b53;
    margin-top: 30px;
    border-left: 5px solid #c8a95d;
    padding-left: 12px;
}

h3 {
    font-size: 14px;
    color: #334e68;
    margin-top: 22px;
}

p, li {
    font-size: 11pt;
}

blockquote {
    border-left: 4px solid #c8a95d;
    background: #f8f6ef;
    padding: 12px 16px;
    margin: 18px 0;
}

code {
    font-family: Consolas, monospace;
    background: #f4f4f4;
    padding: 2px 4px;
    border-radius: 4px;
}

pre {
    background: #f5f7fa;
    border: 1px solid #d9e2ec;
    border-radius: 8px;
    padding: 14px;
    overflow-wrap: break-word;
    white-space: pre-wrap;
    font-size: 9pt;
}

table {
    border-collapse: collapse;
    width: 100%;
    margin: 16px 0;
}

th, td {
    border: 1px solid #d9e2ec;
    padding: 8px;
    vertical-align: top;
}

th {
    background: #f0f4f8;
}

hr {
    border: none;
    border-top: 1px solid #d9e2ec;
    margin: 24px 0;
}

.footer-note {
    margin-top: 40px;
    font-size: 9pt;
    color: #627d98;
}
"""


def markdown_to_pdf_html(markdown_text: str, title: str = "Rapport SparkOne Advanced") -> str:
    """Convertit le Markdown du rapport en HTML imprimable pour export PDF."""
    try:
        import markdown as markdown_lib
    except ImportError as exc:
        raise SystemExit(
            "Le package `markdown` est requis pour l'export PDF. "
            "Installe-le avec : python -m pip install markdown playwright"
        ) from exc

    try:
        import html
        safe_title = html.escape(title)
    except Exception:
        safe_title = title

    body = markdown_lib.markdown(
        markdown_text,
        extensions=["extra", "tables", "toc", "sane_lists"],
        output_format="html5",
    )

    return f"""<!doctype html>
<html lang="fr">
<head>
    <meta charset="utf-8">
    <title>{safe_title}</title>
    <style>{PDF_EXPORT_CSS}</style>
</head>
<body>
    <main class="report-container">
        {body}
        <div class="footer-note">
            Rapport généré par SparkOne Advanced CrewAI.
            Aucun contenu n'est publiable sans validation humaine.
        </div>
    </main>
</body>
</html>
"""


def export_markdown_report_to_pdf(
    markdown_path: Path,
    pdf_path: Path | None = None,
    open_pdf: bool = False,
) -> Path:
    """Exporte un rapport Markdown SparkOne en PDF via Playwright/Chromium."""
    markdown_path = Path(markdown_path).resolve()

    if not markdown_path.exists():
        raise FileNotFoundError(f"Rapport Markdown introuvable : {markdown_path}")

    if pdf_path is None:
        pdf_path = markdown_path.with_suffix(".pdf")
    else:
        pdf_path = Path(pdf_path).resolve()

    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise SystemExit(
            "Le package `playwright` est requis pour l'export PDF. "
            "Installe-le avec : python -m pip install markdown playwright ; python -m playwright install chromium"
        ) from exc

    markdown_text = markdown_path.read_text(encoding="utf-8", errors="ignore")
    html = markdown_to_pdf_html(markdown_text)
    html_path = pdf_path.with_suffix(".html")
    html_path.write_text(html, encoding="utf-8")

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page()
            page.goto(html_path.as_uri(), wait_until="networkidle")
            page.pdf(
                path=str(pdf_path),
                format="A4",
                print_background=True,
                margin={
                    "top": "16mm",
                    "right": "14mm",
                    "bottom": "16mm",
                    "left": "14mm",
                },
            )
            browser.close()
    except Exception as exc:
        raise SystemExit(
            "Export PDF impossible. Vérifie que Chromium Playwright est installé : "
            "python -m playwright install chromium"
        ) from exc

    if open_pdf:
        if hasattr(os, "startfile"):
            os.startfile(str(pdf_path))  # type: ignore[attr-defined]
        else:
            import webbrowser
            webbrowser.open(pdf_path.as_uri())

    return pdf_path


def export_pdf_if_requested(args, output_dir):
    if getattr(args, "no_export_pdf", False):
        print("Export PDF désactivé par l'utilisateur.")
        return

    if not getattr(args, "export_pdf", True):
        return

    report_md = Path(output_dir) / "sparkone_advanced_report.md"

    if not report_md.exists():
        print(f"Export PDF ignoré : rapport Markdown introuvable : {report_md}")
        return

    pdf_path = export_markdown_report_to_pdf(
        markdown_path=report_md,
        open_pdf=getattr(args, "open_pdf", False),
    )

    print(f"Rapport PDF généré : {pdf_path}")


def prepare_human_validation(qa_outputs: Dict[str, Any]) -> Dict[str, Any]:
    human = qa_outputs.get("human_validation_preparation", {}) or {}
    if not isinstance(human, dict) or not human:
        human = {
            "validation_status": "WAITING_APPROVAL",
            "items_to_validate": [
                "Résumé exécutif",
                "Positionnement recommandé",
                "Recommandations SEO initiales",
                "Stratégie de contenu social",
                "Plan d'action 30 jours",
            ],
            "points_requiring_human_decision": [
                "Vérifier les hypothèses issues des données manquantes.",
                "Choisir les contenus réellement publiables.",
            ],
            "available_actions": ["approve", "request_revision", "reject"],
            "revision_prompt_template": "Décrivez la correction souhaitée : ton, budget, SEO, contenu, ciblage ou faisabilité.",
        }
    human["validation_status"] = "WAITING_APPROVAL"
    human["human_validation_required"] = True
    return human


def run_interactive_validation(
    final_report: Dict[str, Any],
    brief: Dict[str, Any],
    brief_outputs: Dict[str, Any],
    marketing_outputs: Dict[str, Any],
    qa_outputs: Dict[str, Any],
    llm: Any,
    runtime: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    human_validation = prepare_human_validation(qa_outputs)

    print("\nLe dossier SparkOne Advanced est prêt.")
    print("Statut : WAITING_APPROVAL")
    print("\nOptions :")
    print("1. Valider")
    print("2. Demander une révision")
    print("3. Rejeter")
    choice = input("Choix [1/2/3] : ").strip()

    if choice == "1":
        human_validation.update({
            "validation_status": "APPROVED",
            "human_decision": "approve",
            "validated_at": utc_now_iso(),
        })
        final_report["metadata"]["status"] = "APPROVED"
        return final_report, qa_outputs, human_validation

    if choice == "3":
        reason = input("Motif du rejet : ").strip()
        human_validation.update({
            "validation_status": "REJECTED",
            "human_decision": "reject",
            "decision_comment": reason,
            "validated_at": utc_now_iso(),
        })
        final_report["metadata"]["status"] = "REJECTED"
        return final_report, qa_outputs, human_validation

    if choice == "2":
        revision_request = input("Quelle correction souhaitez-vous demander ?\n> ").strip()
        if not revision_request:
            revision_request = "Rendre le dossier plus clair, plus prudent et plus réaliste."

        revision_bundle = run_revision_crew(
            llm=llm,
            inputs={
                **runtime,
                "final_report": final_report,
                "brief_outputs": brief_outputs,
                "marketing_outputs": marketing_outputs,
                "qa_outputs": qa_outputs,
                "revision_request": revision_request,
            },
        )
        revision_outputs = flatten_crew_outputs(revision_bundle)
        if revision_outputs.get("revision_copywriting"):
            marketing_outputs["copywriting_positioning"] = revision_outputs["revision_copywriting"]
        if revision_outputs.get("revision_project_manager"):
            final_report["revision_summary"] = revision_outputs["revision_project_manager"]
        if revision_outputs.get("revision_brand_guardian"):
            qa_outputs["brand_guardian_qa_after_revision"] = revision_outputs["revision_brand_guardian"]

        human_validation.update({
            "validation_status": "WAITING_APPROVAL",
            "human_decision": "request_revision",
            "revision_request": revision_request,
            "revision_executed": True,
            "available_actions": ["approve", "request_revision", "reject"],
        })
        final_report["metadata"]["status"] = "WAITING_APPROVAL"
        final_report["marketing_strategy"]["copywriting_positioning"] = marketing_outputs.get("copywriting_positioning", {})
        return final_report, qa_outputs, human_validation

    return final_report, qa_outputs, human_validation


def check_config() -> None:
    required = [
        CONFIG_DIR / "agents.yaml",
        CONFIG_DIR / "tasks.yaml",
        CONFIG_DIR / "crews.yaml",
        CONFIG_DIR / "sparkone_limits.yaml",
        CONFIG_DIR / "validation_rules.yaml",
        DATA_DIR / "client_brief_full.json",
        DATA_DIR / "forbidden_claims.json",
    ]
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        raise SystemExit("Fichiers manquants :\n" + "\n".join(missing))
    for path in required:
        if path.suffix in {".yaml", ".yml"}:
            load_yaml(path)
        elif path.suffix == ".json":
            json.loads(path.read_text(encoding="utf-8"))
    web_rules_path = CONFIG_DIR / "web_search_rules.yaml"
    if web_rules_path.exists():
        load_yaml(web_rules_path)
    print("Configuration SparkOne Advanced OK.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SparkOne Advanced CrewAI multi-crews")
    parser.add_argument("--brief", default=str(DEFAULT_BRIEF_PATH), help="Chemin vers un brief client JSON/YAML/Markdown/TXT")
    parser.add_argument("--brief-text", default="", help="Brief client libre directement saisi dans la commande CLI")
    parser.add_argument("--brief-text-file", default="", help="Fichier TXT contenant un brief libre à normaliser avant exécution")
    parser.add_argument("--interactive-brief", action="store_true", help="Permet de saisir/coller un brief libre dans le terminal, puis FIN")
    parser.add_argument("--questionnaire-brief", action="store_true", help="Lance le questionnaire CLI complet GleamGen question par question")
    parser.add_argument("--dry-normalize-brief", action="store_true", help="Normalise le brief CLI en JSON puis s'arrête sans lancer CrewAI")
    parser.add_argument("--brief-document", default="", help="Fichier client à importer automatiquement : JSON, Markdown, TXT ou PDF")
    parser.add_argument("--dry-import-document", action="store_true", help="Importe et normalise le document client en brief JSON puis s'arrête sans lancer CrewAI")
    parser.add_argument("--briefs-dir", default="", help="Dossier contenant plusieurs briefs clients à traiter en lot")
    parser.add_argument("--output-dir", default="", help="Dossier de sortie pour un brief unique")
    parser.add_argument("--output-root", default=str(OUTPUT_DIR), help="Dossier racine de sortie en mode multi-clients")
    parser.add_argument("--skip-business-viability", action="store_true", help="Désactive le Business Viability Crew optionnel")
    parser.add_argument("--interactive-validation", action="store_true", help="Affiche la validation humaine simulée")
    parser.add_argument("--force-strategy", action="store_true", help="Lance la stratégie même si le brief est inférieur à 50/100")
    parser.add_argument("--enable-web-search", action="store_true", help="Active la recherche web contrôlée Ollama pour marché/SEO/business")
    parser.add_argument("--disable-web-search", action="store_true", help="Désactive explicitement la recherche web, même si .env l'active")
    parser.add_argument("--web-search-max-queries", type=int, default=5, help="Nombre maximum de requêtes web contrôlées")
    parser.add_argument("--web-search-max-results", type=int, default=5, help="Nombre maximum de résultats par requête web, max Ollama 10")
    parser.add_argument("--web-search-endpoint", default="", help="Endpoint web search. Défaut : OLLAMA_WEB_SEARCH_ENDPOINT ou https://ollama.com/api/web_search")
    parser.add_argument("--web-search-timeout", type=int, default=25, help="Timeout réseau par requête web en secondes")
    parser.add_argument("--web-search-dry-run", action="store_true", help="Prépare les requêtes web sans appeler l'API")
    parser.add_argument("--check-config", action="store_true", help="Vérifie la structure/config sans lancer CrewAI")
    parser.add_argument(
        "--export-pdf",
        action="store_true",
        help="Exporte automatiquement le rapport Markdown final en PDF",
    )
    parser.add_argument(
        "--open-pdf",
        action="store_true",
        help="Ouvre automatiquement le PDF final après génération",
    )
    return parser.parse_args()


def resolve_path(path_text: str) -> Path:
    path = Path(path_text)
    if not path.is_absolute():
        path = BASE_DIR / path
    return path


def iter_brief_files(directory: Path) -> List[Path]:
    if not directory.exists():
        raise SystemExit(f"Dossier de briefs introuvable : {directory}")
    allowed = {".json", ".yaml", ".yml", ".md", ".txt"}
    files = sorted(path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in allowed)
    if not files:
        raise SystemExit(f"Aucun brief JSON/YAML/Markdown trouvé dans : {directory}")
    return files


def output_dir_for_brief(output_root: Path, brief_path: Path) -> Path:
    try:
        raw = load_brief(brief_path)
        brand_name = str(get_nested(raw, "brand_identity.brand_name", brief_path.stem) or brief_path.stem)
    except Exception:
        brand_name = brief_path.stem
    return output_root / slugify(brand_name)


def run_pipeline(args: argparse.Namespace, brief_path: Path, output_dir: Path) -> Dict[str, Any]:
    configure_output_paths(output_dir)

    brief = load_brief(brief_path)
    runtime = load_runtime_context(brief)
    llm = build_llm()

    brand_name = get_nested(brief, "brand_identity.brand_name", "Non renseigné")
    print("\nSparkOne Advanced Crew — démarrage")
    print(f"- Brief : {brief_path}")
    print(f"- Client : {brand_name}")
    print(f"- Business Viability Crew : {'désactivé' if args.skip_business_viability else 'activé'}")
    print("- Publication externe : désactivée")

    append_memory_event("brief_loaded", {"brief_path": str(brief_path), "brand_name": brand_name})

    brief_bundle = run_brief_intelligence_crew(llm=llm, inputs=runtime)
    brief_outputs = flatten_crew_outputs(brief_bundle)

    brief_analysis = brief_outputs.get("brief_intake_analysis", {}) or {}
    score = int(brief_analysis.get("brief_completion_score", 0) if isinstance(brief_analysis, dict) else 0)
    strategy_decision = decision_from_score(score)
    if args.force_strategy:
        strategy_decision["can_launch_strategy"] = True
        strategy_decision["strategy_launch_status"] += "_FORCED"
        strategy_decision["message"] += " Lancement forcé par option CLI."

    print(f"\nScore de complétude brief : {score}/100")
    print(f"Décision : {strategy_decision['strategy_launch_status']}")

    sparkmemory = brief_outputs.get("sparkmemory_build", {}) or {}
    save_json(SPARKMEMORY_JSON_PATH, sparkmemory)
    append_memory_event("sparkmemory_updated", {"brand_name": brand_name, "memory_confidence_score": sparkmemory.get("memory_confidence_score") if isinstance(sparkmemory, dict) else None})

    marketing_outputs: Dict[str, Any] = {}
    business_outputs: Dict[str, Any] = {}
    web_research: Dict[str, Any] = build_disabled_web_research()

    if strategy_decision.get("can_launch_strategy") and is_web_search_enabled(args):
        print("\nRecherche web contrôlée : activée")
        web_research = run_controlled_web_research(
            brief=brief,
            brief_outputs=brief_outputs,
            strategy_decision=strategy_decision,
            options={
                "api_key": os.getenv("OLLAMA_API_KEY", "").strip(),
                "endpoint": args.web_search_endpoint or os.getenv("OLLAMA_WEB_SEARCH_ENDPOINT", "https://ollama.com/api/web_search"),
                "max_queries": args.web_search_max_queries,
                "max_results": args.web_search_max_results,
                "timeout": args.web_search_timeout,
                "dry_run": args.web_search_dry_run,
            },
        )
        save_json(WEB_RESEARCH_JSON_PATH, web_research)
        save_text(WEB_RESEARCH_MD_PATH, render_web_research_markdown(web_research))
        print(f"- Statut web : {web_research.get('status')}")
        print(f"- Sources web : {len(web_research.get('sources', []) or [])}")
    else:
        print("\nRecherche web contrôlée : désactivée")

    runtime = {**runtime, "web_research": web_research}

    if strategy_decision.get("can_launch_strategy"):
        marketing_bundle = run_marketing_strategy_crew(
            llm=llm,
            inputs={**runtime, "brief_outputs": brief_outputs, "sparkmemory": sparkmemory, "strategy_decision": strategy_decision},
        )
        marketing_outputs = flatten_crew_outputs(marketing_bundle)

        if not args.skip_business_viability:
            business_bundle = run_business_viability_crew(
                llm=llm,
                inputs={**runtime, "brief_outputs": brief_outputs, "sparkmemory": sparkmemory, "strategy_decision": strategy_decision},
            )
            business_outputs = flatten_crew_outputs(business_bundle)
    else:
        marketing_outputs = {
            "market_analysis": {"market_summary": "Non lancé : brief insuffisant.", "risks": [strategy_decision["message"]], "mini_swot": {}},
            "seo_strategy": {"priority_keywords": [], "recommended_pages": [], "content_ideas": [], "quick_wins": [], "thirty_day_seo_priority": "Compléter le brief."},
            "copywriting_positioning": {"value_proposition": "À clarifier après complément du brief."},
            "social_content_plan": {"content_pillars": [], "post_ideas": [], "sample_posts": [], "two_week_calendar": [], "format_recommendations": []},
        }

    final_report = consolidate_with_project_manager(
        brief=brief,
        brief_outputs=brief_outputs,
        marketing_outputs=marketing_outputs,
        business_outputs=business_outputs,
        strategy_decision=strategy_decision,
        web_research=web_research,
    )

    validation_bundle = run_validation_quality_crew(
        llm=llm,
        inputs={
            **runtime,
            "brief_outputs": brief_outputs,
            "sparkmemory": sparkmemory,
            "marketing_outputs": marketing_outputs,
            "business_outputs": business_outputs,
            "final_report": final_report,
        },
    )
    qa_outputs = flatten_crew_outputs(validation_bundle)
    human_validation = prepare_human_validation(qa_outputs)

    if args.interactive_validation:
        final_report, qa_outputs, human_validation = run_interactive_validation(
            final_report=final_report,
            brief=brief,
            brief_outputs=brief_outputs,
            marketing_outputs=marketing_outputs,
            qa_outputs=qa_outputs,
            llm=llm,
            runtime=runtime,
        )

    final_report["qa_outputs"] = qa_outputs
    final_report["human_validation"] = human_validation

    save_json(REPORT_JSON_PATH, final_report)
    save_json(QA_JSON_PATH, qa_outputs)
    save_json(HUMAN_VALIDATION_JSON_PATH, human_validation)
    save_text(REPORT_MD_PATH, render_markdown(final_report, qa_outputs, human_validation))
    pdf_report_path = export_pdf_if_requested(args, OUTPUT_DIR)

    append_memory_event("advanced_report_generated", {
        "brand_name": brand_name,
        "status": final_report.get("metadata", {}).get("status"),
        "report_md": str(REPORT_MD_PATH),
        "report_json": str(REPORT_JSON_PATH),
        "qa_report": str(QA_JSON_PATH),
        "human_validation": str(HUMAN_VALIDATION_JSON_PATH),
        "web_research_json": str(WEB_RESEARCH_JSON_PATH) if web_research.get("enabled") else "",
        "web_research_md": str(WEB_RESEARCH_MD_PATH) if web_research.get("enabled") else "",
        "report_pdf": str(pdf_report_path) if pdf_report_path else "",
    })

    print("\nSparkOne Advanced terminé.")
    print(f"- Dossier sortie         : {OUTPUT_DIR}")
    print(f"- Rapport Markdown       : {REPORT_MD_PATH}")
    print(f"- Rapport JSON           : {REPORT_JSON_PATH}")
    print(f"- Rapport QA             : {QA_JSON_PATH}")
    print(f"- Validation humaine     : {HUMAN_VALIDATION_JSON_PATH}")
    print(f"- SparkMemory client     : {SPARKMEMORY_JSON_PATH}")
    if web_research.get("enabled"):
        print(f"- Recherche web JSON    : {WEB_RESEARCH_JSON_PATH}")
        print(f"- Recherche web MD      : {WEB_RESEARCH_MD_PATH}")
    print("- Statut initial livrable : WAITING_APPROVAL")

    return {
        "brief_path": str(brief_path),
        "brand_name": brand_name,
        "output_dir": str(OUTPUT_DIR),
        "report_md": str(REPORT_MD_PATH),
        "report_json": str(REPORT_JSON_PATH),
        "report_pdf": str(pdf_report_path) if pdf_report_path else "",
    }


def main() -> None:
    load_dotenv(BASE_DIR / ".env", override=False)
    args = parse_args()

    if args.check_config:
        check_config()
        return

    if args.brief_document:
        document = load_client_document(args.brief_document)

        print("\nImport documentaire client")
        print(f"- Fichier : {document['source_name']}")
        print(f"- Type    : {document['document_type']}")
        print(f"- Taille  : {document['char_count']} caractères")

        if document["document_type"] == "json" and looks_like_sparkone_brief(document.get("raw_json")):
            brief = normalize_brief(document["raw_json"])
            import_mode = "json_direct"
        else:
            free_text = document_to_free_brief_text(document)
            brief = brief_from_free_text(free_text, source_label=f"document:{document['source_name']}")
            import_mode = "document_text_normalized"

        brief.setdefault("source_document_metadata", {})
        brief["source_document_metadata"].update({
            "source_path": document["source_path"],
            "source_name": document["source_name"],
            "document_type": document["document_type"],
            "import_mode": import_mode,
            "imported_at": utc_now_iso(),
            "char_count": document["char_count"],
        })

        imported_brief_path = save_imported_document_brief(
            brief=brief,
            source_name=document["source_name"],
        )

        print(f"- Brief normalisé : {imported_brief_path}")

        if args.dry_import_document:
            print("\nImport terminé. Aucun crew lancé.")
            return

        if args.output_dir:
            output_dir = resolve_path(args.output_dir)
        else:
            brand_name = str(get_nested(brief, "brand_identity.brand_name", imported_brief_path.stem) or imported_brief_path.stem)
            output_dir = OUTPUT_DIR / slugify(brand_name)

        run_pipeline(args=args, brief_path=imported_brief_path, output_dir=output_dir)
        return

    if args.questionnaire_brief:
        questionnaire_brief = read_questionnaire_brief()
        questionnaire_path = save_generated_brief(questionnaire_brief, prefix="questionnaire")
        print(f"\nBrief questionnaire normalisé : {questionnaire_path}")
        if args.dry_normalize_brief:
            print("Normalisation terminée. CrewAI n'a pas été lancé.")
            return
        if args.output_dir:
            output_dir = resolve_path(args.output_dir)
        else:
            brand_name = str(get_nested(questionnaire_brief, "brand_identity.brand_name", questionnaire_path.stem) or questionnaire_path.stem)
            output_dir = OUTPUT_DIR / slugify(brand_name)
        run_pipeline(args=args, brief_path=questionnaire_path, output_dir=output_dir)
        return

    cli_text = ""
    cli_source = ""
    if args.brief_text:
        cli_text = args.brief_text
        cli_source = "--brief-text"
    elif args.brief_text_file:
        text_file = resolve_path(args.brief_text_file)
        if not text_file.exists():
            raise SystemExit(f"Fichier de brief texte introuvable : {text_file}")
        cli_text = text_file.read_text(encoding="utf-8")
        cli_source = str(text_file)
    elif args.interactive_brief:
        cli_text = read_interactive_brief()
        cli_source = "--interactive-brief"

    if cli_text:
        cli_brief_path = save_cli_brief(cli_text, output_hint=cli_source)
        print(f"\nBrief CLI normalisé : {cli_brief_path}")
        if args.dry_normalize_brief:
            print("Normalisation terminée. CrewAI n'a pas été lancé.")
            return
        if args.output_dir:
            output_dir = resolve_path(args.output_dir)
        else:
            normalized = load_brief(cli_brief_path)
            brand_name = str(get_nested(normalized, "brand_identity.brand_name", cli_brief_path.stem) or cli_brief_path.stem)
            output_dir = OUTPUT_DIR / slugify(brand_name)
        run_pipeline(args=args, brief_path=cli_brief_path, output_dir=output_dir)
        return

    if args.briefs_dir:
        briefs_dir = resolve_path(args.briefs_dir)
        output_root = resolve_path(args.output_root)
        brief_files = iter_brief_files(briefs_dir)

        print("\nSparkOne Advanced — mode multi-clients")
        print(f"- Dossier briefs : {briefs_dir}")
        print(f"- Dossier sorties : {output_root}")
        print(f"- Nombre de briefs : {len(brief_files)}")

        summary: List[Dict[str, Any]] = []
        for index, brief_file in enumerate(brief_files, start=1):
            print("\n" + "=" * 80)
            print(f"Client {index}/{len(brief_files)} — {brief_file.name}")
            print("=" * 80)
            client_output_dir = output_dir_for_brief(output_root, brief_file)
            result = run_pipeline(args=args, brief_path=brief_file, output_dir=client_output_dir)
            summary.append(result)

        summary_path = output_root / "batch_summary.json"
        save_json(summary_path, summary)
        print("\nTraitement multi-clients terminé.")
        print(f"- Synthèse batch : {summary_path}")
        return

    brief_path = resolve_path(args.brief)
    if args.output_dir:
        output_dir = resolve_path(args.output_dir)
    else:
        output_dir = OUTPUT_DIR
    run_pipeline(args=args, brief_path=brief_path, output_dir=output_dir)


if __name__ == "__main__":
    main()
