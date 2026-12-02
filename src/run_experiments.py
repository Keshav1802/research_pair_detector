"""CLI runner executing scientific conflict prompting strategies across all paper pairs."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.config import resolve_llm_config
from src.llm_client import LLMClient
from src.papers import download_all_papers, extract_all_papers, load_pair_texts
from src.prompts import STRATEGIES, build_prompt


def ensure_extracted_papers(gold_dir: Path, papers_dir: Path, extracted_dir: Path) -> None:
    """Ensure extracted JSONs exist for every gold-label paper pair."""
    expected = []
    for gold_file in sorted(gold_dir.glob("*.json")):
        pair_id = json.loads(gold_file.read_text(encoding="utf-8"))["pair_id"]
        expected.extend([extracted_dir / f"{pair_id}_paper_a.json", extracted_dir / f"{pair_id}_paper_b.json"])

    if expected and all(path.exists() for path in expected):
        return

    download_all_papers(gold_dir, papers_dir)
    extract_all_papers(gold_dir, papers_dir, extracted_dir)


def run_suite(
    gold_dir: Path,
    extracted_dir: Path,
    output_dir: Path,
    strategies: list[str],
    text_scope: str,
    provider: str | None = None,
    model: str | None = None,
    env_path: Path = Path(".env"),
    resume: bool = False,
) -> dict[str, Any]:
    """Run the selected prompting strategies over all paper pairs and write JSON outputs."""
    config = resolve_llm_config(env_path=env_path, provider_override=provider, model_override=model)
    client = LLMClient(config)
    pairs = load_pair_texts(gold_dir=gold_dir, extracted_dir=extracted_dir, text_scope=text_scope)

    scope_dir = output_dir / text_scope
    scope_dir.mkdir(parents=True, exist_ok=True)

    runs: list[dict[str, Any]] = []
    for pair in pairs:
        pair_id = pair["pair_id"]
        for strategy in strategies:
            out_file = scope_dir / f"{pair_id}__{strategy}.json"
            if resume and out_file.exists():
                record = json.loads(out_file.read_text(encoding="utf-8"))
                runs.append(record)
                print(
                    f"[{text_scope}] {pair_id} | {strategy} -> "
                    f"{record['prediction']['conflict_type']} (cached)"
                )
                continue

            system_prompt, user_prompt = build_prompt(pair, strategy)
            result = client.complete_json(system_prompt, user_prompt)
            record = {
                "pair_id": pair_id,
                "strategy": strategy,
                "text_scope": text_scope,
                "provider": config.provider,
                "model": config.model,
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "input_chars": {
                    "paper_a": len(pair["paper_a"]["text"]),
                    "paper_b": len(pair["paper_b"]["text"]),
                },
                "prediction": result["prediction"],
                "raw_text": result["raw_text"],
                "usage": result["usage"],
                "latency_sec": result["latency_sec"],
            }
            out_file.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
            runs.append(record)
            print(
                f"[{text_scope}] {pair_id} | {strategy} -> "
                f"{record['prediction']['conflict_type']} ({record['latency_sec']}s)"
            )

    manifest = {
        "text_scope": text_scope,
        "provider": config.provider,
        "model": config.model,
        "strategies": strategies,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "runs": runs,
    }
    (scope_dir / "results.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Run prompting strategies on scientific paper pairs.")
    parser.add_argument("--gold-dir", type=Path, default=Path("gold_labels"))
    parser.add_argument("--papers-dir", type=Path, default=Path("data/papers"))
    parser.add_argument("--extracted-dir", type=Path, default=Path("data/extracted"))
    parser.add_argument("--output-dir", type=Path, default=Path("outputs"))
    parser.add_argument("--strategies", nargs="+", default=list(STRATEGIES), choices=list(STRATEGIES))
    parser.add_argument("--text-scope", default="abstracts", choices=["abstracts", "sections"])
    parser.add_argument("--provider", default=None, help="Override LLM_PROVIDER from .env.")
    parser.add_argument("--model", default=None, help="Override LLM_MODEL from .env.")
    parser.add_argument("--env-file", type=Path, default=Path(".env"))
    parser.add_argument("--resume", action="store_true", help="Reuse existing per-run JSON files if present.")
    args = parser.parse_args()

    ensure_extracted_papers(args.gold_dir, args.papers_dir, args.extracted_dir)
    run_suite(
        gold_dir=args.gold_dir,
        extracted_dir=args.extracted_dir,
        output_dir=args.output_dir,
        strategies=args.strategies,
        text_scope=args.text_scope,
        provider=args.provider,
        model=args.model,
        env_path=args.env_file,
        resume=args.resume,
    )


if __name__ == "__main__":
    main()
