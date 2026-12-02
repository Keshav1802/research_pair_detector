# Scientific Conflict Detection with Prompting (Assignment 1)

Course project for **Engineering with Generative AI (Winter Semester 2026/27)**.

This repository implements a reproducible prompting pipeline that detects and classifies scientific disagreements across three computer science paper pairs (`kumar-pair1`, `kumar-pair2`, `kumar-pair3`) and compares model outputs against human-written gold labels.

## Paper Pairs

| Pair ID | Paper A | Paper B | Gold Conflict Type |
| --- | --- | --- | --- |
| `kumar-pair1` | *Neural Collaborative Filtering* (He et al., 2017) | *Neural Collaborative Filtering vs. Matrix Factorization Revisited* (Rendle et al., 2020) | `replication_failure` |
| `kumar-pair2` | *Emergent Abilities of Large Language Models* (Wei et al., 2022) | *Are Emergent Abilities of Large Language Models a Mirage?* (Schaeffer et al., 2023) | `methodological_disagreement` |
| `kumar-pair3` | *Scaling Laws for Neural Language Models* (Kaplan et al., 2020) | *Training Compute-Optimal Large Language Models* (Hoffmann et al., 2022) | `effect_size_disagreement` |

## Repository Layout

- `gold_labels/`: Reference gold-label JSON files (`kumar-pair1.json`, `kumar-pair2.json`, `kumar-pair3.json`).
- `src/papers.py`: Downloads the six open-access arXiv PDFs into `data/papers/` and extracts page text + abstracts into `data/extracted/`.
- `src/config.py`: Loads `.env` and resolves API credentials (`gemini`, `openai`, `groq`, `openrouter`, or `openai_compatible`).
- `src/prompts.py`: Implements three prompting strategies (`zero_shot`, `few_shot`, `structured_comparison`) with identical Paper A / Paper B formatting.
- `src/llm_client.py`: Thin HTTP client with JSON extraction, schema validation, and 429/5xx retry backoff.
- `src/run_experiments.py`: Executes prompting strategies over `abstracts` or `sections` and writes per-run and combined JSON outputs (`--resume` supported).
- `src/evaluate.py`: Compares predictions against `gold_labels/` and generates summary tables.
- `outputs/`: Saved experiment JSON outputs (`outputs/abstracts/`, `outputs/sections/`) and manual evaluation scores (`outputs/manual_scores.json`).
- `report.pdf` & `report.md`: Two-page Assignment 1 report (generated via `scripts/build_report.py`).
- `tests/test_pipeline.py`: Unit tests for gold-label schemas, prompt consistency, JSON parsing, retry delay parsing, and evaluation logic.

## Setup

1. Create a virtual environment (optional) and install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Configure your LLM API provider by copying `.env.example` to `.env` and filling in your API key:
   ```bash
   cp .env.example .env
   ```
   Supported providers:
   - `gemini` (`GEMINI_API_KEY`, default `gemini-3.5-flash-lite`)
   - `openai` (`OPENAI_API_KEY`, default `gpt-4o-mini`)
   - `groq` (`GROQ_API_KEY`, default `llama-3.3-70b-versatile`)
   - `openrouter` (`OPENROUTER_API_KEY`, default `meta-llama/llama-3.3-70b-instruct:free`)
   - `openai_compatible` (`LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`)

## Running & Reproducing Outputs

1. Download and extract all six PDFs:
   ```bash
   python -m src.papers
   ```

2. Run all three prompting strategies on the paper abstracts (consistent texts across strategies):
   ```bash
   python -m src.run_experiments --text-scope abstracts --strategies zero_shot few_shot structured_comparison
   ```

3. Run the abstract-vs-sections ablation (abstracts + high-signal extracted PDF pages):
   ```bash
   python -m src.run_experiments --text-scope sections --strategies zero_shot few_shot structured_comparison --resume
   ```

4. Evaluate generated JSON outputs against `gold_labels/`:
   ```bash
   python -m src.evaluate --results outputs/abstracts/results.json
   python -m src.evaluate --results outputs/sections/results.json
   ```

5. Rebuild the two-page PDF report (`report.pdf`):
   ```bash
   python scripts/build_report.py
   ```

6. Run unit tests:
   ```bash
   pytest -v
   ```
