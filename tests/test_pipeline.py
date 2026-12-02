"""Unit tests for gold-label validation, prompt construction, JSON parsing, and evaluation."""

from __future__ import annotations

import json
from pathlib import Path

from src.evaluate import count_sentences, evaluate_results
from src.llm_client import _parse_retry_delay_seconds, extract_json_object, normalize_conflict_prediction
from src.papers import extract_abstract, load_gold_labels, select_relevant_sections
from src.prompts import CONFLICT_CATEGORIES, STRATEGIES, build_prompt, format_paper_pair_context


def test_gold_labels_schema_and_types() -> None:
    records = load_gold_labels(Path("gold_labels"))
    assert len(records) == 3
    required_keys = {
        "pair_id",
        "domain",
        "paper_a",
        "paper_b",
        "conflicting_claim",
        "conflict_type",
        "evidence_a",
        "evidence_b",
        "explanation",
    }
    for record in records:
        assert required_keys.issubset(record.keys())
        assert record["conflict_type"] in CONFLICT_CATEGORIES
        for slot in ("paper_a", "paper_b"):
            assert {"title", "authors", "year", "doi_or_url"}.issubset(record[slot].keys())


def test_prompt_paper_texts_are_consistent_across_strategies() -> None:
    pair_payload = {
        "pair_id": "test-pair",
        "domain": "computer science",
        "paper_a": {"title": "Paper One", "year": 2020, "text": "Abstract A content."},
        "paper_b": {"title": "Paper Two", "year": 2023, "text": "Abstract B content."},
    }
    expected_block = format_paper_pair_context(pair_payload)
    for strategy in STRATEGIES:
        system_prompt, user_prompt = build_prompt(pair_payload, strategy)
        assert system_prompt
        assert "=== PAPER A ===" in user_prompt
        assert "=== PAPER B ===" in user_prompt
        assert expected_block in user_prompt


def test_json_extraction_and_normalization() -> None:
    raw = """Here is the output:
```json
{
  "conflicting_claim": "Method A beats Method B.",
  "conflict_type": "Replication Failure",
  "explanation": "Paper A claims gains. Paper B fails to reproduce them."
}
```"""
    parsed = extract_json_object(raw)
    normalized = normalize_conflict_prediction(parsed)
    assert normalized["conflict_type"] == "replication_failure"
    assert normalized["is_valid_conflict_type"] is True
    assert count_sentences(normalized["explanation"]) == 2


def test_extract_abstract_handles_standard_and_headingless_formats() -> None:
    standard = "Title\nAbstract\nFirst sentence. Second sentence.\n1. Introduction\nBody."
    headingless = "Title\nAuthors\n★Equal contributions\nWe study scaling. Equal scaling holds.\n1. Introduction\nBody."
    assert extract_abstract(standard) == "First sentence. Second sentence."
    assert extract_abstract(headingless) == "We study scaling. Equal scaling holds."


def test_select_relevant_sections_excludes_references() -> None:
    extracted = {
        "abstract": "Short abstract.",
        "pages": [
            {"page": 1, "text": "Title Abstract Short abstract."},
            {"page": 2, "text": "Section 2 Experiment results in Table 1 show baseline comparison."},
            {"page": 3, "text": "References\n[1] Someone et al."},
        ],
    }
    excerpt = select_relevant_sections(extracted, peer_abstract="baseline comparison", max_chars=2000)
    assert "Short abstract." in excerpt
    assert "Table 1" in excerpt
    assert "Someone et al." not in excerpt


def test_evaluate_results_counts_exact_matches(tmp_path: Path) -> None:
    results = {
        "text_scope": "abstracts",
        "provider": "gemini",
        "model": "gemini-2.5-flash",
        "runs": [
            {
                "pair_id": "kumar-pair1",
                "strategy": "zero_shot",
                "text_scope": "abstracts",
                "prediction": {
                    "conflicting_claim": "MLP beats dot product",
                    "conflict_type": "replication_failure",
                    "explanation": "Sentence one. Sentence two.",
                },
            }
        ],
    }
    results_file = tmp_path / "results.json"
    results_file.write_text(json.dumps(results), encoding="utf-8")
    ev = evaluate_results(results_file, Path("gold_labels"))
    assert ev["conflict_type_matches"] == 1
    assert ev["by_strategy"]["zero_shot"]["accuracy"] == 1.0


def test_parse_retry_delay_seconds_reads_gemini_retry_info() -> None:
    class DummyResponse:
        headers: dict[str, str] = {}

        def json(self) -> dict:
            return {"error": {"details": [{"retryDelay": "32.5s"}]}}

    assert _parse_retry_delay_seconds(DummyResponse(), default_delay=10.0) == 34.5
