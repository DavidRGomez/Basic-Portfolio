from __future__ import annotations

from pathlib import Path

from markdown_it import MarkdownIt

CSS_PATH = Path(__file__).parent / "templates" / "resume.css"


def render_markdown_to_pdf(markdown_text: str, out_path: Path, *, title: str = "") -> str:
    """Render a markdown string to a PDF at out_path. Returns the path."""
    md = MarkdownIt("commonmark", {"html": False, "linkify": True, "typographer": True})
    body_html = md.render(markdown_text)
    css = CSS_PATH.read_text()
    html = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{title}</title><style>{css}</style></head>"
        f"<body>{body_html}</body></html>"
    )

    try:
        from weasyprint import HTML
    except ImportError as exc:
        raise RuntimeError(
            "WeasyPrint is not installed. Run `pip install weasyprint`."
        ) from exc

    HTML(string=html).write_pdf(str(out_path))
    return str(out_path)
