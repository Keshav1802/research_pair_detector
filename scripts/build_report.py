"""Generate a clean two-page A4 PDF report (report.pdf) using Matplotlib's vector PDF backend."""

from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib.patches as patches
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from pypdf import PdfReader

PAGE_W = 8.27  # A4 width in inches
PAGE_H = 11.69  # A4 height in inches
LEFT = 0.055
RIGHT = 0.945
WIDTH = RIGHT - LEFT

plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["pdf.fonttype"] = 42


def new_page() -> tuple[plt.Figure, plt.Axes]:
    fig = plt.figure(figsize=(PAGE_W, PAGE_H), dpi=150)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    return fig, ax


def draw_section_heading(ax: plt.Axes, y: float, title: str) -> float:
    ax.add_patch(patches.Rectangle((LEFT, y - 0.017), 0.005, 0.020, facecolor="#2563eb", edgecolor="none"))
    ax.text(LEFT + 0.012, y - 0.015, title, fontsize=10.3, fontweight="bold", color="#1e3a8a", va="bottom")
    return y - 0.027


def _text_width_axes(fig: plt.Figure, ax: plt.Axes, text_obj: plt.Text) -> float:
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    bbox = text_obj.get_window_extent(renderer=renderer)
    inv = ax.transAxes.inverted()
    p0 = inv.transform((bbox.x0, bbox.y0))
    p1 = inv.transform((bbox.x1, bbox.y1))
    return float(p1[0] - p0[0])


def draw_wrapped_text(
    fig: plt.Figure,
    ax: plt.Axes,
    x: float,
    y: float,
    text: str,
    wrap_chars: int,
    fontsize: float = 8.1,
    color: str = "#1e293b",
    line_step: float = 0.0145,
    bold_prefix: str = "",
) -> float:
    cur_y = y
    if bold_prefix:
        prefix_obj = ax.text(x, cur_y, bold_prefix, fontsize=fontsize, fontweight="bold", color="#0f172a", va="top")
        prefix_w = _text_width_axes(fig, ax, prefix_obj)
        first_line_budget = max(20, wrap_chars - len(bold_prefix) - 1)
        words = text.split()
        first_line_words: list[str] = []
        used = 0
        while words and (used + len(words[0]) + (1 if first_line_words else 0) <= first_line_budget):
            w = words.pop(0)
            used += len(w) + (1 if first_line_words else 0)
            first_line_words.append(w)
        if first_line_words:
            ax.text(x + prefix_w + 0.011, cur_y, " ".join(first_line_words), fontsize=fontsize, color=color, va="top")
        cur_y -= line_step
        remaining_text = " ".join(words)
    else:
        remaining_text = text

    for line in textwrap.wrap(remaining_text, width=wrap_chars):
        ax.text(x, cur_y, line, fontsize=fontsize, color=color, va="top")
        cur_y -= line_step
    return cur_y


def draw_table(
    ax: plt.Axes,
    y_top: float,
    col_widths: list[float],
    headers: list[str],
    rows: list[list[str]],
    wrap_widths: list[int],
    fontsize: float = 7.2,
    line_h: float = 0.012,
    cell_colors: dict[tuple[int, int], tuple[str, str]] | None = None,
) -> float:
    cell_colors = cell_colors or {}
    x_positions = [LEFT]
    for w in col_widths[:-1]:
        x_positions.append(x_positions[-1] + w)

    hdr_h = 0.024
    for hdr, x, w in zip(headers, x_positions, col_widths):
        ax.add_patch(
            patches.Rectangle(
                (x, y_top - hdr_h),
                w,
                hdr_h,
                facecolor="#eff6ff",
                edgecolor="#cbd5e1",
                linewidth=0.7,
            )
        )
        ax.text(x + 0.004, y_top - hdr_h / 2, hdr, fontsize=fontsize, fontweight="bold", color="#1e3a8a", va="center")

    cur_y = y_top - hdr_h
    for row_idx, row in enumerate(rows):
        wrapped_cells = [
            textwrap.wrap(str(val), width=wrap_w, break_long_words=False, break_on_hyphens=False) or [""]
            for val, wrap_w in zip(row, wrap_widths)
        ]
        max_lines = max(len(c) for c in wrapped_cells)
        row_h = max(0.022, max_lines * line_h + 0.009)
        bg = "#ffffff" if row_idx % 2 == 0 else "#f8fafc"

        for col_idx, (lines, x, w) in enumerate(zip(wrapped_cells, x_positions, col_widths)):
            override_bg, text_color = cell_colors.get((row_idx, col_idx), (bg, "#1e293b"))
            weight = "bold" if (row_idx, col_idx) in cell_colors or col_idx == 0 else "normal"
            ax.add_patch(
                patches.Rectangle(
                    (x, cur_y - row_h),
                    w,
                    row_h,
                    facecolor=override_bg,
                    edgecolor="#cbd5e1",
                    linewidth=0.6,
                )
            )
            text_y = cur_y - 0.0055
            for line in lines:
                ax.text(x + 0.004, text_y, line, fontsize=fontsize, fontweight=weight, color=text_color, va="top")
                text_y -= line_h
        cur_y -= row_h
    return cur_y


def build_page_1() -> plt.Figure:
    fig, ax = new_page()

    ax.text(LEFT, 0.956, "Assignment 1: Detecting Scientific Conflicts with Prompting", fontsize=11.8, fontweight="bold", color="#0f172a")
    ax.text(LEFT, 0.937, "Engineering with Generative AI  |  Winter Semester 2026/27", fontsize=8.3, color="#475569")
    ax.text(RIGHT, 0.956, "Prefix: kumar-pair{1,2,3}", fontsize=7.8, color="#334155", ha="right")
    ax.text(RIGHT, 0.938, "Model: gemini-3.5-flash-lite (T=0.5)", fontsize=7.8, color="#334155", ha="right")
    ax.plot([LEFT, RIGHT], [0.928, 0.928], color="#1d4ed8", linewidth=1.8)

    y = 0.909
    y = draw_section_heading(ax, y, "1. Paper Pair Selection & Gold-Label Rationale")
    y = draw_wrapped_text(
        fig,
        ax,
        LEFT,
        y,
        "Following the assignment guidance to inspect replication studies, benchmark re-evaluations, and direct follow-up critiques in computer science, we selected three open-access arXiv pairs covering three distinct conflict categories:",
        wrap_chars=112,
        fontsize=8.0,
        line_step=0.014,
    )
    y -= 0.005

    pair_headers = ["Pair ID", "Paper A", "Paper B", "Gold Type", "Substantive Disagreement"]
    pair_widths = [0.098, 0.200, 0.212, 0.175, WIDTH - 0.685]
    pair_wraps = [12, 26, 27, 28, 28]
    pair_rows = [
        [
            "kumar-pair1",
            "Neural Collaborative Filtering (He et al., 2017; arXiv:1708.05031)",
            "Neural Collaborative Filtering vs. Matrix Factorization Revisited (Rendle et al., 2020; arXiv:2005.09683)",
            "replication_failure",
            "Paper B re-runs Paper A's MovieLens 1M & Pinterest HR@10/NDCG@10 setup with tuned dot-product MF and overturns NeuMF's gains.",
        ],
        [
            "kumar-pair2",
            "Emergent Abilities of Large Language Models (Wei et al., 2022; arXiv:2206.07682)",
            "Are Emergent Abilities of Large Language Models a Mirage? (Schaeffer et al., 2023; arXiv:2304.15004)",
            "methodological_disagreement",
            "Paper A sees sharp BIG-Bench scaling jumps; Paper B shows >92% occur under nonlinear metrics and turn smooth under continuous Brier Score.",
        ],
        [
            "kumar-pair3",
            "Scaling Laws for Neural Language Models (Kaplan et al., 2020; arXiv:2001.08361)",
            "Training Compute-Optimal Large Language Models (Hoffmann et al., 2022; arXiv:2203.15556)",
            "effect_size_disagreement",
            "Both fit power laws, but Kaplan estimates N ~ C^0.73, D ~ C^0.27 vs. Hoffmann's N ~ C^0.50, D ~ C^0.50 (70B Chinchilla > 280B Gopher).",
        ],
    ]
    y = draw_table(ax, y, pair_widths, pair_headers, pair_rows, pair_wraps, fontsize=6.75, line_h=0.0115)

    y -= 0.015
    y = draw_section_heading(ax, y, "2. Prompting Strategies & Consistent Input Design")
    y = draw_wrapped_text(
        fig,
        ax,
        LEFT,
        y,
        "All strategies received identical Paper A and Paper B text blocks (Title, Year, and extracted Abstract) alongside the six category definitions and JSON schema requirements (conflicting_claim, conflict_type, explanation in 2-4 sentences):",
        wrap_chars=112,
        fontsize=8.0,
        line_step=0.014,
    )
    y -= 0.005

    card_h = 0.098
    card_gap = 0.012
    card_w = (WIDTH - 2 * card_gap) / 3
    cards = [
        (
            "1. zero_shot",
            "Direct instruction defining the 6 conflict_type categories and asking for the 3-key JSON output straight from Paper A and Paper B texts.",
        ),
        (
            "2. few_shot",
            "Adds 2 domain-disjoint worked examples (ICU delirium scope mismatch; sparse-attention methodological disagreement) showing single-claim phrasing.",
        ),
        (
            "3. structured_comparison",
            "Requires intermediate JSON fields (shared_question, paper_a_position, paper_b_position, divergence_reason) before emitting final label & explanation.",
        ),
    ]
    for idx, (ctitle, cdesc) in enumerate(cards):
        cx = LEFT + idx * (card_w + card_gap)
        ax.add_patch(patches.Rectangle((cx, y - card_h), card_w, card_h, facecolor="#f8fafc", edgecolor="#cbd5e1", linewidth=0.8))
        ax.text(cx + 0.008, y - 0.010, ctitle, fontsize=7.9, fontweight="bold", color="#1e3a8a", va="top")
        draw_wrapped_text(fig, ax, cx + 0.008, y - 0.028, cdesc, wrap_chars=36, fontsize=7.1, line_step=0.012, color="#334155")
    y -= card_h + 0.014

    y = draw_section_heading(ax, y, "3. Experimental Results (Abstracts Alone vs. Sections Ablation)")
    y = draw_wrapped_text(
        fig,
        ax,
        LEFT,
        y,
        "Table 1 reports all 9 abstract-only runs against our gold labels (1 row per pair and strategy). Explanation quality is manually scored from 1 (wrong) to 5 (matches reference gold explanation). The rightmost column shows category accuracy when providing PDF body excerpts.",
        wrap_chars=114,
        fontsize=7.9,
        line_step=0.014,
    )
    y -= 0.005

    res_headers = ["Pair ID", "Strategy", "Gold Type", "Predicted Type (Abstracts)", "Type", "Claim", "Expl.", "Sections"]
    res_widths = [0.095, 0.145, 0.205, 0.205, 0.050, 0.064, 0.048, WIDTH - 0.812]
    res_wraps = [12, 24, 30, 30, 6, 8, 5, 10]
    res_rows = [
        ["kumar-pair1", "zero_shot", "replication_failure", "contradictory_results", "No", "Yes", "3/5", "Yes"],
        ["kumar-pair1", "few_shot", "replication_failure", "methodological_disagreement", "No", "Yes", "3/5", "Yes"],
        ["kumar-pair1", "structured_comparison", "replication_failure", "replication_failure", "Yes", "Yes", "4/5", "Yes"],
        ["kumar-pair2", "zero_shot", "methodological_disagreement", "methodological_disagreement", "Yes", "Partial", "4/5", "Yes"],
        ["kumar-pair2", "few_shot", "methodological_disagreement", "methodological_disagreement", "Yes", "Yes", "4/5", "Yes"],
        ["kumar-pair2", "structured_comparison", "methodological_disagreement", "definition_scope_mismatch", "No", "Yes", "3/5", "Yes"],
        ["kumar-pair3", "zero_shot", "effect_size_disagreement", "contradictory_results", "No", "Partial", "3/5", "Yes"],
        ["kumar-pair3", "few_shot", "effect_size_disagreement", "effect_size_disagreement", "Yes", "Yes", "3/5", "Yes"],
        ["kumar-pair3", "structured_comparison", "effect_size_disagreement", "effect_size_disagreement", "Yes", "Partial", "4/5", "Yes"],
    ]
    res_colors: dict[tuple[int, int], tuple[str, str]] = {}
    for r_idx, row in enumerate(res_rows):
        res_colors[(r_idx, 4)] = ("#dcfce7", "#15803d") if row[4] == "Yes" else ("#fee2e2", "#b91c1c")
        res_colors[(r_idx, 5)] = ("#dcfce7", "#15803d") if row[5] == "Yes" else ("#fef3c7", "#b45309")
        res_colors[(r_idx, 7)] = ("#dcfce7", "#15803d")

    y = draw_table(ax, y, res_widths, res_headers, res_rows, res_wraps, fontsize=6.7, line_h=0.0115, cell_colors=res_colors)

    y -= 0.010
    summary_text = (
        "On abstracts alone, zero_shot achieved 1/3 type accuracy (avg. 3.3/5) and twice emitted two-sided meta-summaries for conflicting_claim (Partial). "
        "Both few_shot and structured_comparison reached 2/3 accuracy, with structured_comparison yielding the highest explanation quality (3.7/5). "
        "Providing extracted body pages (--text-scope sections) raised category accuracy from 5/9 (55.6%) to 9/9 (100%) across all strategies."
    )
    box_h = 0.072
    ax.add_patch(patches.Rectangle((LEFT, y - box_h), WIDTH, box_h, facecolor="#f8fafc", edgecolor="#cbd5e1", linewidth=0.8))
    ax.add_patch(patches.Rectangle((LEFT, y - box_h), 0.005, box_h, facecolor="#0284c7", edgecolor="none"))
    draw_wrapped_text(fig, ax, LEFT + 0.012, y - 0.008, summary_text, wrap_chars=106, fontsize=7.6, line_step=0.0135, bold_prefix="Summary:")
    return fig


def build_page_2() -> plt.Figure:
    fig, ax = new_page()

    y = 0.955
    y = draw_section_heading(ax, y, "4. Failure Case Analysis (Abstracts Alone)")

    failures = [
        (
            "Failure 1 - Category Drift in kumar-pair2 (structured_comparison, abstracts)",
            "The model predicted definition_scope_mismatch instead of methodological_disagreement. In its intermediate paper_b_position field, it accurately noted 'nonlinear or discontinuous evaluation metrics,' yet its final explanation drifted to 'nonlinear metric definitions' and concluded 'the disagreement stems from differing definitions and measurement frameworks regarding what constitutes an emergent capability.' Forcing a divergence_reason step caused semantic drift around the word 'definitions', pulling the classifier toward definition_scope_mismatch instead of experimental metric choice.",
        ),
        (
            "Failure 2 - Binary Framing & Hallucination in kumar-pair3 (zero_shot & few_shot, abstracts)",
            "zero_shot predicted contradictory_results because Kaplan's abstract advises 'training very large models on a relatively modest amount of data' while Hoffmann's abstract argues parameters and tokens should scale equally—and never mentions Kaplan et al. or numerical exponents. Without power-law exponents (0.73/0.27 vs. 0.50/0.50), the difference appears binary. Meanwhile, few_shot predicted effect_size_disagreement correctly but hallucinated: 'Both papers agree that ... many existing models are undertrained,' falsely projecting Paper B's critique onto Paper A (this disappeared in sections mode).",
        ),
        (
            "Failure 3 - Worked-Example Anchor Bias in kumar-pair1 (few_shot, abstracts)",
            "Our second few-shot example illustrated methodological_disagreement on a benchmark re-evaluation. Combined with Rendle et al.'s abstract phrase 'proper hyperparameter selection,' few_shot predicted methodological_disagreement instead of replication_failure. By contrast, structured_comparison caught the replication context from 'revisit the experiments of the NCF paper.'",
        ),
    ]

    for heading, body in failures:
        wrapped = textwrap.wrap(body, width=108)
        card_h = 0.025 + len(wrapped) * 0.0138 + 0.008
        ax.add_patch(patches.Rectangle((LEFT, y - card_h), WIDTH, card_h, facecolor="#fff7ed", edgecolor="#fed7aa", linewidth=0.8))
        ax.add_patch(patches.Rectangle((LEFT, y - card_h), 0.005, card_h, facecolor="#ea580c", edgecolor="none"))
        ax.text(LEFT + 0.012, y - 0.007, heading, fontsize=8.0, fontweight="bold", color="#9a3412", va="top")
        draw_wrapped_text(fig, ax, LEFT + 0.012, y - 0.024, body, wrap_chars=108, fontsize=7.75, line_step=0.0138, color="#1e293b")
        y -= card_h + 0.010

    y -= 0.004
    y = draw_section_heading(ax, y, "5. Can Scientific Conflicts Be Identified from Abstracts Alone?")
    y = draw_wrapped_text(
        fig,
        ax,
        LEFT,
        y,
        "Only superficially. Abstracts often reveal whether two studies conflict (especially in reply/revisit papers such as Rendle et al. and Schaeffer et al.), yet abstract-only prompting achieved only 5/9 (55.6%) conflict-type accuracy and lacked the concrete empirical evidence required for faithful explanations:",
        wrap_chars=110,
        fontsize=8.0,
        line_step=0.014,
    )
    y -= 0.005

    miss_headers = ["Pair ID", "What Abstracts Show", "Critical Evidence Missing from Abstracts"]
    miss_widths = [0.115, 0.375, WIDTH - 0.490]
    miss_wraps = [13, 45, 50]
    miss_rows = [
        [
            "kumar-pair1",
            "Paper A proposes MLP-based NCF; Paper B revisits NCF and reports tuned dot-product MF beats learned MLPs.",
            "Datasets (MovieLens 1M, Pinterest), metrics (HR@10, NDCG@10), NeuMF results (He et al. Sec. 4, Fig. 4, Table 3), and Rendle et al. Table 1 (MF 0.7294 vs. MLP+GMF 0.7093).",
        ],
        [
            "kumar-pair2",
            "Paper A claims sharp, unpredictable emergence at scale; Paper B attributes emergence to nonlinear/discontinuous metrics.",
            "Exact emergence-inducing metrics (Multiple Choice Grade, Exact String Match), >92% BIG-Bench meta-analysis (Fig. 5), and smooth LaMDA Brier Score curves (Fig. 6).",
        ],
        [
            "kumar-pair3",
            "Paper A favors large models on modest data; Paper B advocates equal scaling of model size and training tokens.",
            "Power-law exponents (0.73/0.27 in Kaplan Sec. 6 Eq. 6.1 & Table 6 vs. 0.50/0.50 in Hoffmann Sec. 3 Table 2) and why Kaplan erred (fixed LR schedule, excluded embeddings).",
        ],
    ]
    y = draw_table(ax, y, miss_widths, miss_headers, miss_rows, miss_wraps, fontsize=7.3, line_h=0.0122)

    y -= 0.011
    rag_text = (
        "In our sections ablation, giving the LLM up to 8,500 characters of keyword-selected PDF pages lifted category accuracy from 5/9 to 9/9 (100%) "
        "and eliminated both the Pair 2 category drift and the Pair 3 hallucination. However, heuristic page-level selection still missed Kaplan's Table 6 / Eq. 6.1 "
        "(pp. 16, 20) and Hoffmann's Table 2 (p. 8, which also suffers from PDF font-encoding artifacts such as '0\"50'), so none of the explanations cited exact "
        "scaling exponents. Targeted chunking and passage retrieval (RAG) in Assignment 2 are needed to surface exact tables, equations, and cross-paper diagnostic passages reliably."
    )
    y = draw_wrapped_text(fig, ax, LEFT, y, rag_text, wrap_chars=108, fontsize=7.9, line_step=0.014, bold_prefix="Motivation for Assignment 2 (RAG):")

    y -= 0.012
    disc_text = (
        "Google Antigravity (Gemini 4 Hydrogen) was used to scaffold the Python repository, PDF download/extraction utilities (src/papers.py), "
        "prompting and evaluation pipeline (src/prompts.py, src/llm_client.py, src/run_experiments.py, src/evaluate.py), unit tests (tests/test_pipeline.py), "
        "and PDF report layout script (scripts/build_report.py). All paper pairs, gold-label JSON annotations, API execution runs (gemini-3.5-flash-lite), "
        "failure diagnoses, and manual 1-5 scores were reviewed and verified by the author."
    )
    disc_lines = textwrap.wrap("AI Coding Assistant Disclosure: " + disc_text, width=108)
    disc_h = len(disc_lines) * 0.0135 + 0.016
    ax.add_patch(patches.Rectangle((LEFT, y - disc_h), WIDTH, disc_h, facecolor="#f1f5f9", edgecolor="#cbd5e1", linewidth=0.8))
    draw_wrapped_text(fig, ax, LEFT + 0.010, y - 0.008, disc_text, wrap_chars=108, fontsize=7.5, line_step=0.0135, bold_prefix="AI Coding Assistant Disclosure:")
    return fig


def main() -> None:
    pdf_path = Path("report.pdf").resolve()
    with PdfPages(str(pdf_path)) as pdf:
        for builder in (build_page_1, build_page_2):
            fig = builder()
            pdf.savefig(fig)
            plt.close(fig)

    num_pages = len(PdfReader(str(pdf_path)).pages)
    print(f"Generated {pdf_path.name} ({num_pages} pages)")
    if num_pages > 2:
        raise RuntimeError(f"Report exceeds 2-page limit: {num_pages} pages")


if __name__ == "__main__":
    main()
