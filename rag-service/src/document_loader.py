

import os
import json
import re
from bs4 import BeautifulSoup
from pypdf import PdfReader
import markdown as md_lib

from config import RAW_DIR, PROCESSED_DIR


def load_txt(filepath: str) -> list[dict]:
    with open(filepath, "r", encoding="utf-8") as f:
        text = f.read()
    return [{"text": text, "section_heading": None, "page_number": None}]


def load_markdown(filepath: str) -> list[dict]:
    """
    Converts markdown to plain text but keeps track of section headers,
    since '#'/'##' headers are exactly what the recursive chunker splits on.
    """
    with open(filepath, "r", encoding="utf-8") as f:
        raw_md = f.read()

    html = md_lib.markdown(raw_md)
    soup = BeautifulSoup(html, "html.parser")

    sections = []
    current_heading = None
    current_text_parts = []

    for element in soup.descendants:
        if element.name in ("h1", "h2", "h3", "h4"):
            # flush the previous section before starting a new one
            if current_text_parts:
                sections.append({
                    "text": "\n".join(current_text_parts).strip(),
                    "section_heading": current_heading,
                    "page_number": None,
                })
                current_text_parts = []
            current_heading = element.get_text().strip()
        elif element.name in ("p", "li") and element.get_text().strip():
            current_text_parts.append(element.get_text().strip())

    if current_text_parts:
        sections.append({
            "text": "\n".join(current_text_parts).strip(),
            "section_heading": current_heading,
            "page_number": None,
        })

    return sections if sections else [{"text": raw_md, "section_heading": None, "page_number": None}]


def load_html(filepath: str) -> list[dict]:
    with open(filepath, "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f.read(), "html.parser")

    # strip non-content tags before extracting text
    for tag in soup(["script", "style", "nav", "footer"]):
        tag.decompose()

    sections = []
    current_heading = None
    current_text_parts = []

    for element in soup.descendants:
        if getattr(element, "name", None) in ("h1", "h2", "h3", "h4"):
            if current_text_parts:
                sections.append({
                    "text": "\n".join(current_text_parts).strip(),
                    "section_heading": current_heading,
                    "page_number": None,
                })
                current_text_parts = []
            current_heading = element.get_text().strip()
        elif getattr(element, "name", None) in ("p", "li", "td") and element.get_text().strip():
            current_text_parts.append(element.get_text().strip())

    if current_text_parts:
        sections.append({
            "text": "\n".join(current_text_parts).strip(),
            "section_heading": current_heading,
            "page_number": None,
        })

    return sections if sections else [{"text": soup.get_text(), "section_heading": None, "page_number": None}]


def load_pdf(filepath: str) -> list[dict]:
    """Returns one entry per page, so page_number metadata is preserved for citations."""
    reader = PdfReader(filepath)
    sections = []
    for page_num, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            sections.append({"text": text, "section_heading": None, "page_number": page_num})
    return sections


LOADERS = {
    ".txt": load_txt,
    ".md": load_markdown,
    ".html": load_html,
    ".htm": load_html,
    ".pdf": load_pdf,
}


def normalize_whitespace(text: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", text)).strip()


def process_file(filepath: str) -> list[dict]:
    """
    Loads one file and returns a list of normalized sections, each tagged
    with the source filename. This is the unit that gets written to
    data/processed/ and later handed to the chunker.
    """
    ext = os.path.splitext(filepath)[1].lower()
    loader = LOADERS.get(ext)
    if loader is None:
        raise ValueError(f"Unsupported file type: {ext}")

    filename = os.path.basename(filepath)
    sections = loader(filepath)

    normalized = []
    for sec in sections:
        text = normalize_whitespace(sec["text"])
        if not text:
            continue
        normalized.append({
            "source": filename,
            "text": text,
            "section_heading": sec.get("section_heading"),
            "page_number": sec.get("page_number"),
        })
    return normalized


def process_and_save(filepath: str, processed_dir: str = PROCESSED_DIR) -> str:
    """
    Processes a raw file and writes the normalized output as JSON to
    data/processed/<filename>.json. Returns the path written.

    This is the function the ingestion job (triggered by Spring Boot's upload
    endpoint) will call.
    """
    os.makedirs(processed_dir, exist_ok=True)
    normalized = process_file(filepath)

    filename = os.path.basename(filepath)
    out_path = os.path.join(processed_dir, f"{filename}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(normalized, f, ensure_ascii=False, indent=2)

    return out_path


def load_all_processed(processed_dir: str = PROCESSED_DIR) -> list[dict]:
    """Loads every already-processed document section from disk (used when re-chunking without re-parsing)."""
    all_sections = []
    if not os.path.isdir(processed_dir):
        return all_sections
    for filename in os.listdir(processed_dir):
        if filename.endswith(".json"):
            with open(os.path.join(processed_dir, filename), "r", encoding="utf-8") as f:
                all_sections.extend(json.load(f))
    return all_sections


def process_all_raw(raw_dir: str = RAW_DIR, processed_dir: str = PROCESSED_DIR) -> list[dict]:
    """Processes every unprocessed-or-not raw file in raw_dir. Used by the initial ingest CLI/endpoint."""
    all_sections = []
    if not os.path.isdir(raw_dir):
        return all_sections
    for filename in os.listdir(raw_dir):
        filepath = os.path.join(raw_dir, filename)
        if not os.path.isfile(filepath):
            continue
        ext = os.path.splitext(filename)[1].lower()
        if ext not in LOADERS:
            continue
        process_and_save(filepath, processed_dir)
    return load_all_processed(processed_dir)
