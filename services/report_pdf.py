from __future__ import annotations

import os
from pathlib import Path

import markdown
from playwright.sync_api import sync_playwright


PDF_CSS = """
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


def markdown_to_html(markdown_text: str, title: str = "Rapport SparkOne Advanced") -> str:
    body = markdown.markdown(
        markdown_text,
        extensions=[
            "extra",
            "tables",
            "toc",
            "sane_lists",
        ],
        output_format="html5",
    )

    return f"""<!doctype html>
<html lang="fr">
<head>
    <meta charset="utf-8">
    <title>{title}</title>
    <style>{PDF_CSS}</style>
</head>
<body>
    <main class="report-container">
        {body}
        <div class="footer-note">
            Rapport généré par SparkOne Advanced CrewAI WebSearch Pro.
            Aucun contenu n'est publiable sans validation humaine.
        </div>
    </main>
</body>
</html>
"""


def export_markdown_report_to_pdf(
    markdown_path: str | Path,
    pdf_path: str | Path | None = None,
    open_pdf: bool = False,
) -> Path:
    markdown_path = Path(markdown_path).resolve()

    if not markdown_path.exists():
        raise FileNotFoundError(f"Rapport Markdown introuvable : {markdown_path}")

    if pdf_path is None:
        pdf_path = markdown_path.with_suffix(".pdf")
    else:
        pdf_path = Path(pdf_path).resolve()

    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    markdown_text = markdown_path.read_text(encoding="utf-8", errors="ignore")
    html = markdown_to_html(markdown_text)

    html_path = pdf_path.with_suffix(".html")
    html_path.write_text(html, encoding="utf-8")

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

    if open_pdf:
        os.startfile(str(pdf_path))

    return pdf_path