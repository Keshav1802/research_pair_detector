"""Prompt builders for scientific conflict detection strategies."""

from __future__ import annotations

from typing import Any

CONFLICT_CATEGORIES: dict[str, str] = {
    "contradictory_results": "The studies report opposing findings for the same question.",
    "methodological_disagreement": (
        "Differences in methods, data, or experimental setups lead to different conclusions."
    ),
    "replication_failure": "A later study cannot reproduce a result reported by an earlier study.",
    "definition_scope_mismatch": (
        "The apparent conflict may come from different definitions, populations, or conditions."
    ),
    "effect_size_disagreement": (
        "Both studies find an effect in the same direction but estimate very different magnitudes."
    ),
    "outdated_information": "A claim from an earlier paper is challenged by more recent evidence.",
}

STRATEGIES: tuple[str, ...] = ("zero_shot", "few_shot", "structured_comparison")


def format_categories_block() -> str:
    """Format the six canonical conflict types and their definitions."""
    return "\n".join(f"- {name}: {desc}" for name, desc in CONFLICT_CATEGORIES.items())


def format_paper_pair_context(pair_payload: dict[str, Any]) -> str:
    """Render Paper A and Paper B texts consistently across all prompting strategies."""
    paper_a = pair_payload["paper_a"]
    paper_b = pair_payload["paper_b"]
    return (
        f"Domain: {pair_payload['domain']}\n\n"
        f"=== PAPER A ===\n"
        f"Title: {paper_a['title']}\n"
        f"Year: {paper_a['year']}\n"
        f"Text:\n{paper_a['text']}\n\n"
        f"=== PAPER B ===\n"
        f"Title: {paper_b['title']}\n"
        f"Year: {paper_b['year']}\n"
        f"Text:\n{paper_b['text']}"
    )


FEW_SHOT_EXAMPLES = """Example 1:
=== PAPER A ===
Title: Early Mobility Reduces ICU Delirium in Ventilated Adults (2019)
Text: In a single-center trial of 180 surgical ICU patients, daily protocolized physical therapy reduced delirium incidence from 42% to 21%.
=== PAPER B ===
Title: Multi-Center Evaluation of Early Mobilization in Mixed Critical Care Units (2023)
Text: Across 12 medical-surgical ICUs (n=1,420), early mobilization showed no significant reduction in delirium among patients with severe septic shock, though mild postoperative subgroups showed modest benefit.
Expected JSON:
{
  "conflicting_claim": "Early mobilization consistently reduces delirium incidence across ICU patient populations.",
  "conflict_type": "definition_scope_mismatch",
  "explanation": "Paper A reports a large reduction in delirium within a single-center surgical ICU cohort, whereas Paper B finds no overall effect in a broader multi-center critical care population. The divergence reflects differing patient severity and clinical scope rather than a direct failure under identical conditions."
}

Example 2:
=== PAPER A ===
Title: Sparse Attention Matches Dense Transformers on Document Classification (2021)
Text: Using local-window sparse attention, our model achieves 94.1% accuracy on LongDoc-10K while cutting memory by 60%, establishing parity with full self-attention.
=== PAPER B ===
Title: Re-evaluating Sparse Attention Under Long-Range Dependency Stress Tests (2024)
Text: We show that Paper A's LongDoc-10K benchmark is solvable from first-paragraph cues; when evaluated on full-document cross-reference splits, sparse attention drops 18 points below dense self-attention.
Expected JSON:
{
  "conflicting_claim": "Local-window sparse attention matches full dense self-attention on long-document classification.",
  "conflict_type": "methodological_disagreement",
  "explanation": "Paper A concludes sparse attention matches dense attention based on overall accuracy on LongDoc-10K. Paper B demonstrates that this benchmark mostly rewards shallow first-paragraph cues and that changing the evaluation setup to cross-document reasoning exposes a large performance gap."
}"""


def build_prompt(pair_payload: dict[str, Any], strategy: str) -> tuple[str, str]:
    """Build (system_prompt, user_prompt) for a given pair and strategy."""
    if strategy not in STRATEGIES:
        raise ValueError(f"Unknown strategy={strategy!r}; expected one of {STRATEGIES}.")

    paper_context = format_paper_pair_context(pair_payload)
    categories = format_categories_block()

    system_prompt = (
        "You are an expert scientific literature analyst. "
        "Your task is to identify and classify the core scientific disagreement between Paper A and Paper B. "
        "Return ONLY valid JSON with no surrounding markdown or commentary."
    )

    if strategy == "zero_shot":
        user_prompt = (
            "Read the two scientific texts below (Paper A and Paper B) and identify the conflict between them.\n\n"
            f"Allowed conflict_type values:\n{categories}\n\n"
            "Return a JSON object with exact keys:\n"
            '- "conflicting_claim": a concise single-sentence statement of the main claim on which the papers disagree\n'
            '- "conflict_type": exactly one category name from the allowed list above\n'
            '- "explanation": 2 to 4 sentences explaining how the papers disagree and why\n\n'
            f"{paper_context}"
        )
        return system_prompt, user_prompt

    if strategy == "few_shot":
        user_prompt = (
            "Read the two scientific texts below (Paper A and Paper B) and classify their scientific disagreement.\n\n"
            f"Allowed conflict_type values:\n{categories}\n\n"
            "Follow the format and reasoning quality demonstrated in these worked examples:\n\n"
            f"{FEW_SHOT_EXAMPLES}\n\n"
            "Now analyze the target pair below and return ONLY a JSON object with keys "
            '"conflicting_claim", "conflict_type", and "explanation" (2 to 4 sentences).\n\n'
            f"{paper_context}"
        )
        return system_prompt, user_prompt

    # structured_comparison
    user_prompt = (
        "Compare Paper A and Paper B using a structured evidence comparison before choosing the final conflict label.\n\n"
        f"Allowed conflict_type values:\n{categories}\n\n"
        "First verify whether both papers address the same research question, what Paper A claims, what Paper B claims, "
        "and whether the disagreement comes from opposing empirical outcomes, a failed replication of an earlier paper's setup, "
        "different metrics/setups/methods, scope differences, or different estimated effect magnitudes.\n\n"
        "Return a JSON object with exact keys:\n"
        '- "shared_question": one sentence stating the common research question\n'
        '- "paper_a_position": one sentence summarizing Paper A\'s claim and stated evidence\n'
        '- "paper_b_position": one sentence summarizing Paper B\'s claim and stated evidence\n'
        '- "divergence_reason": one sentence identifying the root cause of divergence\n'
        '- "conflicting_claim": a concise single-sentence statement of the main claim on which the papers disagree\n'
        '- "conflict_type": exactly one category name from the allowed list above\n'
        '- "explanation": 2 to 4 sentences explaining the disagreement clearly and faithfully\n\n'
        f"{paper_context}"
    )
    return system_prompt, user_prompt
