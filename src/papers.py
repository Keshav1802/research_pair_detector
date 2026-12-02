"""Utilities for downloading open-access paper PDFs and extracting page text."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import requests
from pypdf import PdfReader

DEFAULT_USER_AGENT = "research-pair-detector/0.1 (academic-assignment)"


def load_gold_labels(gold_dir: Path) -> list[dict[str, Any]]:
    """Load and return all gold-label JSON files sorted by pair_id."""
    records = []
    for path in sorted(gold_dir.glob("*.json")):
        with path.open("r", encoding="utf-8") as handle:
            records.append(json.load(handle))
    return sorted(records, key=lambda item: item["pair_id"])


def normalize_pdf_url(url: str) -> str:
    """Ensure arXiv links point directly to a downloadable PDF endpoint."""
    if "arxiv.org/abs/" in url:
        return url.replace("arxiv.org/abs/", "arxiv.org/pdf/")
    return url


def download_pdf(url: str, dest: Path, timeout: int = 60) -> Path:
    """Download a PDF if not already present on disk."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 10_000:
        return dest

    pdf_url = normalize_pdf_url(url)
    response = requests.get(
        pdf_url,
        headers={"User-Agent": DEFAULT_USER_AGENT},
        timeout=timeout,
        allow_redirects=True,
    )
    response.raise_for_status()
    content_type = response.headers.get("content-type", "").lower()
    if "pdf" not in content_type and not response.content.startswith(b"%PDF"):
        raise ValueError(f"Expected PDF from {pdf_url}, got content-type={content_type!r}")
    dest.write_bytes(response.content)
    return dest


LIGATURE_MAP = str.maketrans(
    {
        "\ufb00": "ff",
        "\ufb01": "fi",
        "\ufb02": "fl",
        "\ufb03": "ffi",
        "\ufb04": "ffl",
        "\ufb05": "ft",
        "\ufb06": "st",
    }
)


def normalize_pdf_text(text: str) -> str:
    """Normalize PDF ligatures and line-break hyphenations while keeping paragraphs readable."""
    normalized = text.translate(LIGATURE_MAP)
    normalized = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", normalized)
    return normalized


def extract_pdf_pages(pdf_path: Path) -> dict[str, Any]:
    """Extract per-page text and attempt to parse the abstract from the opening pages."""
    reader = PdfReader(str(pdf_path))
    pages: list[dict[str, Any]] = []
    for idx, page in enumerate(reader.pages, start=1):
        text = normalize_pdf_text(page.extract_text() or "")
        pages.append({"page": idx, "text": text})

    first_two_pages = "\n".join(p["text"] for p in pages[:2])
    abstract = extract_abstract(first_two_pages)
    return {
        "pdf_file": pdf_path.name,
        "num_pages": len(pages),
        "abstract": abstract,
        "pages": pages,
    }


def extract_abstract(text: str) -> str:
    """Extract the abstract block from the beginning pages of a paper."""
    cleaned = re.sub(r"[ \t]+", " ", text)
    stop_pattern = (
        r"(?:\n\s*(?:1[\.\s]+introduction|ccs concepts|keywords|index terms|"
        r"i\.\s+introduction|∗\s*equal contribution|\*\s*equal contribution|"
        r"contributions:|arxiv:\d))"
    )
    match = re.search(rf"(?is)\babstract\b[\s:\.\n-]*(.+?){stop_pattern}", cleaned)
    if not match:
        match = re.search(
            rf"(?is)(?:★\s*equal contributions?|equal contributions?)\s*\n+(.+?){stop_pattern}",
            cleaned,
        )
    if match:
        return re.sub(r"\s+", " ", match.group(1)).strip()
    return ""


EVIDENCE_MARKERS = (
    "experiment",
    "evaluation",
    "table",
    "figure",
    "result",
    "metric",
    "baseline",
    "approach",
    "summary",
    "finding",
    "discussion",
    "conclusion",
    "outperform",
    "hyperparameter",
    "comparison",
)


def _strip_after_references(pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop bibliography/reference pages so section selection stays in paper content."""
    kept: list[dict[str, Any]] = []
    for page in pages:
        text = page["text"]
        if page["page"] > 2 and re.search(r"(?im)^\s*(?:\d+\.?\s+)?references\s*$", text):
            break
        kept.append(page)
    return kept or pages


def select_relevant_sections(
    extracted: dict[str, Any],
    peer_abstract: str = "",
    max_chars: int = 8500,
) -> str:
    """Select the abstract plus high-signal main-section pages from extracted PDF text."""
    pages = _strip_after_references(extracted.get("pages", []))
    peer_tokens = {
        tok
        for tok in re.findall(r"[a-zA-Z]{5,}", peer_abstract.lower())
        if tok not in {"which", "their", "these", "those", "about", "where", "model", "models", "paper", "using"}
    }

    scored: list[tuple[float, int, str]] = []
    for page in pages:
        pno = page["page"]
        raw = re.sub(r"\s+", " ", page["text"]).strip()
        if not raw or pno == 1:
            continue
        lower = raw.lower()
        marker_hits = sum(lower.count(marker) for marker in EVIDENCE_MARKERS)
        peer_hits = sum(1 for tok in peer_tokens if tok in lower)
        numeric_density = min(len(re.findall(r"\b\d+(?:\.\d+)?%?", raw)) / 20.0, 2.0)
        score = marker_hits * 1.5 + peer_hits * 0.8 + numeric_density
        scored.append((score, pno, raw))

    top_pages = sorted(scored, key=lambda item: item[0], reverse=True)[:5]
    ordered_pages = sorted(top_pages, key=lambda item: item[1])

    chunks = [f"Abstract:\n{extracted.get('abstract', '').strip()}"]
    used = len(chunks[0])
    for _, pno, text in ordered_pages:
        snippet = text[: max(800, min(1600, max_chars - used))]
        if not snippet or used >= max_chars:
            break
        block = f"\n\n[Excerpt from Page {pno}]\n{snippet}"
        chunks.append(block)
        used += len(block)
    return "".join(chunks).strip()


def load_pair_texts(
    gold_dir: Path,
    extracted_dir: Path,
    text_scope: str = "abstracts",
    max_section_chars: int = 8500,
) -> list[dict[str, Any]]:
    """Build consistent Paper A and Paper B text payloads for each gold-label pair."""
    if text_scope not in {"abstracts", "sections"}:
        raise ValueError(f"Unsupported text_scope={text_scope!r}; expected 'abstracts' or 'sections'.")

    pairs: list[dict[str, Any]] = []
    for record in load_gold_labels(gold_dir):
        pair_id = record["pair_id"]
        ext_a = json.loads((extracted_dir / f"{pair_id}_paper_a.json").read_text(encoding="utf-8"))
        ext_b = json.loads((extracted_dir / f"{pair_id}_paper_b.json").read_text(encoding="utf-8"))

        if text_scope == "abstracts":
            text_a = ext_a["abstract"].strip()
            text_b = ext_b["abstract"].strip()
        else:
            text_a = select_relevant_sections(ext_a, peer_abstract=ext_b["abstract"], max_chars=max_section_chars)
            text_b = select_relevant_sections(ext_b, peer_abstract=ext_a["abstract"], max_chars=max_section_chars)

        pairs.append(
            {
                "pair_id": pair_id,
                "domain": record["domain"],
                "paper_a": {**record["paper_a"], "text": text_a},
                "paper_b": {**record["paper_b"], "text": text_b},
                "gold": record,
                "text_scope": text_scope,
            }
        )
    return pairs


def download_all_papers(gold_dir: Path, papers_dir: Path) -> list[dict[str, Any]]:
    """Download all paper PDFs referenced in gold_dir."""
    summary: list[dict[str, Any]] = []
    for record in load_gold_labels(gold_dir):
        pair_id = record["pair_id"]
        for slot in ("paper_a", "paper_b"):
            meta = record[slot]
            pdf_path = papers_dir / f"{pair_id}_{slot}.pdf"
            download_pdf(meta["doi_or_url"], pdf_path)
            summary.append(
                {
                    "pair_id": pair_id,
                    "slot": slot,
                    "pdf_file": pdf_path.name,
                    "pdf_bytes": pdf_path.stat().st_size,
                }
            )
    return summary


def extract_all_papers(gold_dir: Path, papers_dir: Path, extracted_dir: Path) -> list[dict[str, Any]]:
    """Extract text from previously downloaded PDFs and save JSON outputs."""
    extracted_dir.mkdir(parents=True, exist_ok=True)
    summary: list[dict[str, Any]] = []
    for record in load_gold_labels(gold_dir):
        pair_id = record["pair_id"]
        for slot in ("paper_a", "paper_b"):
            meta = record[slot]
            pdf_path = papers_dir / f"{pair_id}_{slot}.pdf"
            extracted = extract_pdf_pages(pdf_path)
            extracted["pair_id"] = pair_id
            extracted["slot"] = slot
            extracted["title"] = meta["title"]
            extracted["year"] = meta["year"]
            extracted["doi_or_url"] = meta["doi_or_url"]

            out_path = extracted_dir / f"{pair_id}_{slot}.json"
            out_path.write_text(json.dumps(extracted, indent=2, ensure_ascii=False), encoding="utf-8")
            summary.append(
                {
                    "pair_id": pair_id,
                    "slot": slot,
                    "pdf_bytes": pdf_path.stat().st_size,
                    "num_pages": extracted["num_pages"],
                    "abstract_chars": len(extracted["abstract"]),
                }
            )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Download and extract paper PDFs for all gold-label pairs.")
    parser.add_argument("--gold-dir", type=Path, default=Path("gold_labels"))
    parser.add_argument("--papers-dir", type=Path, default=Path("data/papers"))
    parser.add_argument("--extracted-dir", type=Path, default=Path("data/extracted"))
    parser.add_argument("--download-only", action="store_true", help="Only download PDFs without extracting text.")
    parser.add_argument("--extract-only", action="store_true", help="Only extract text from local PDFs.")
    args = parser.parse_args()

    if args.download_only:
        summary = download_all_papers(args.gold_dir, args.papers_dir)
    elif args.extract_only:
        summary = extract_all_papers(args.gold_dir, args.papers_dir, args.extracted_dir)
    else:
        download_all_papers(args.gold_dir, args.papers_dir)
        summary = extract_all_papers(args.gold_dir, args.papers_dir, args.extracted_dir)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
