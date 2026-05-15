from __future__ import annotations

import json
from pathlib import Path
from typing import Any


SUPPORTED_DOCUMENT_EXTENSIONS = {".json", ".md", ".txt", ".pdf"}


def read_text_file(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore").strip()


def read_json_file(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def read_pdf_file(path: Path) -> str:
    try:
        import pdfplumber
    except ImportError as exc:
        raise ImportError(
            "pdfplumber est requis pour lire les PDF. "
            "Ajoute pdfplumber dans requirements.txt puis relance pip install."
        ) from exc

    pages_text: list[str] = []

    with pdfplumber.open(str(path)) as pdf:
        for index, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            text = text.strip()
            if text:
                pages_text.append(f"\n--- Page {index} ---\n{text}")

    return "\n".join(pages_text).strip()


def load_client_document(path_str: str) -> dict[str, Any]:
    path = Path(path_str).expanduser().resolve()

    if not path.exists():
        raise FileNotFoundError(f"Fichier introuvable : {path}")

    if not path.is_file():
        raise ValueError(f"Le chemin fourni n'est pas un fichier : {path}")

    extension = path.suffix.lower()

    if extension not in SUPPORTED_DOCUMENT_EXTENSIONS:
        raise ValueError(
            f"Extension non supportée : {extension}. "
            f"Extensions acceptées : {sorted(SUPPORTED_DOCUMENT_EXTENSIONS)}"
        )

    if extension == ".json":
        raw_json = read_json_file(path)
        raw_text = json.dumps(raw_json, ensure_ascii=False, indent=2)
        document_type = "json"
    elif extension in {".md", ".txt"}:
        raw_json = None
        raw_text = read_text_file(path)
        document_type = extension.replace(".", "")
    elif extension == ".pdf":
        raw_json = None
        raw_text = read_pdf_file(path)
        document_type = "pdf"
    else:
        raise ValueError(f"Extension non gérée : {extension}")

    if not raw_text.strip():
        raise ValueError(f"Aucun contenu exploitable trouvé dans : {path}")

    return {
        "source_path": str(path),
        "source_name": path.name,
        "document_type": document_type,
        "raw_text": raw_text,
        "raw_json": raw_json,
        "char_count": len(raw_text),
    }


def looks_like_sparkone_brief(data: Any) -> bool:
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


def document_to_free_brief_text(document: dict[str, Any]) -> str:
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

CONTENU DU DOCUMENT
{document["raw_text"]}
""".strip()