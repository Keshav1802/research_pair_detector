"""Evaluation helper comparing predicted conflict JSONs against gold labels."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from src.papers import load_gold_labels
from src.prompts import CONFLICT_CATEGORIES


def count_sentences(text: str) -> int:
    """Count sentences heuristically for checking the 2-4 sentence guideline."""
    cleaned = text.strip()
    if not cleaned:
        return 0
    parts = [part for part in re.split(r"(?<=[.!?])\s+", cleaned) if part.strip()]
    return len(parts)


def evaluate_results(results_path: Path, gold_dir: Path) -> dict[str, Any]:
    """Compare model predictions in results.json against gold labels."""
    manifest = json.loads(results_path.read_text(encoding="utf-8"))
    gold_by_id = {record["pair_id"]: record for record in load_gold_labels(gold_dir)}

    rows: list[dict[str, Any]] = []
    for run in manifest.get("runs", []):
        pair_id = run["pair_id"]
        gold = gold_by_id[pair_id]
        pred = run["prediction"]
        pred_type = pred.get("conflict_type", "")
        gold_type = gold["conflict_type"]
        sentence_count = count_sentences(pred.get("explanation", ""))

        rows.append(
            {
                "pair_id": pair_id,
                "strategy": run["strategy"],
                "text_scope": run["text_scope"],
                "gold_conflict_type": gold_type,
                "pred_conflict_type": pred_type,
                "conflict_type_match": pred_type == gold_type,
                "valid_category": pred_type in CONFLICT_CATEGORIES,
                "explanation_sentences": sentence_count,
                "gold_conflicting_claim": gold["conflicting_claim"],
                "pred_conflicting_claim": pred.get("conflicting_claim", ""),
                "gold_explanation": gold["explanation"],
                "pred_explanation": pred.get("explanation", ""),
            }
        )

    total = len(rows)
    exact_matches = sum(1 for row in rows if row["conflict_type_match"])
    by_strategy: dict[str, dict[str, Any]] = {}
    for strategy in sorted({row["strategy"] for row in rows}):
        subset = [row for row in rows if row["strategy"] == strategy]
        by_strategy[strategy] = {
            "total": len(subset),
            "conflict_type_matches": sum(1 for row in subset if row["conflict_type_match"]),
            "accuracy": round(sum(1 for row in subset if row["conflict_type_match"]) / len(subset), 3),
        }

    return {
        "text_scope": manifest.get("text_scope"),
        "provider": manifest.get("provider"),
        "model": manifest.get("model"),
        "total_runs": total,
        "conflict_type_matches": exact_matches,
        "by_strategy": by_strategy,
        "rows": rows,
    }


def render_markdown_table(evaluation: dict[str, Any]) -> str:
    """Format evaluation rows as a clean Markdown comparison table."""
    lines = [
        f"# Evaluation Summary ({evaluation.get('text_scope')} — {evaluation.get('model')})",
        "",
        f"- Total runs: {evaluation['total_runs']}",
        f"- Exact `conflict_type` matches: {evaluation['conflict_type_matches']}/{evaluation['total_runs']}",
        "",
        "| Pair ID | Strategy | Gold Type | Predicted Type | Type Match | Sentences | Predicted Claim |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in evaluation["rows"]:
        match_mark = "Yes" if row["conflict_type_match"] else "No"
        claim = row["pred_conflicting_claim"].replace("|", "\\|")
        lines.append(
            f"| `{row['pair_id']}` | `{row['strategy']}` | `{row['gold_conflict_type']}` | "
            f"`{row['pred_conflict_type']}` | {match_mark} | {row['explanation_sentences']} | {claim} |"
        )
    lines.append("")
    lines.append("## Side-by-Side Explanations")
    lines.append("")
    for row in evaluation["rows"]:
        lines.append(f"### {row['pair_id']} — `{row['strategy']}`")
        lines.append(f"- **Gold claim**: {row['gold_conflicting_claim']}")
        lines.append(f"- **Pred claim**: {row['pred_conflicting_claim']}")
        lines.append(f"- **Gold explanation**: {row['gold_explanation']}")
        lines.append(f"- **Pred explanation**: {row['pred_explanation']}")
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate prompt outputs against gold labels.")
    parser.add_argument("--results", type=Path, default=Path("outputs/abstracts/results.json"))
    parser.add_argument("--gold-dir", type=Path, default=Path("gold_labels"))
    args = parser.parse_args()

    evaluation = evaluate_results(args.results, args.gold_dir)
    out_dir = args.results.parent
    (out_dir / "evaluation.json").write_text(json.dumps(evaluation, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "comparison_table.md").write_text(render_markdown_table(evaluation), encoding="utf-8")
    print(json.dumps(evaluation["by_strategy"], indent=2))


if __name__ == "__main__":
    main()
