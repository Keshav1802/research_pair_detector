# Assignment 1 Report: Detecting Scientific Conflicts with Prompting

**Course:** Engineering with Generative AI (Winter Semester 2026/27)  
**Model Evaluated:** `gemini-3.5-flash-lite` (`temperature = 0.5`)  

## 1. Selected Paper Pairs & Gold-Label Rationale

Following the assignment guidance to look for replication studies and direct follow-up critiques in computer science, we selected three open-access arXiv paper pairs spanning distinct conflict categories:

| Pair ID | Paper A | Paper B | Gold Conflict Type | Why Meaningful |
| --- | --- | --- | --- | --- |
| `kumar-pair1` | *Neural Collaborative Filtering* (He et al., 2017) | *Neural Collaborative Filtering vs. Matrix Factorization Revisited* (Rendle et al., 2020) | `replication_failure` | Paper B re-evaluates Paper A's exact MovieLens 1M / Pinterest HR@10 & NDCG@10 benchmarks with a properly tuned dot-product MF baseline and shows NeuMF's claimed gains fail to hold. |
| `kumar-pair2` | *Emergent Abilities of Large Language Models* (Wei et al., 2022) | *Are Emergent Abilities of Large Language Models a Mirage?* (Schaeffer et al., 2023) | `methodological_disagreement` | Paper A interprets sudden BIG-Bench accuracy jumps as qualitative scaling shifts; Paper B shows >92% occur under nonlinear/discontinuous metrics and turn smooth under continuous metrics (e.g., Brier Score). |
| `kumar-pair3` | *Scaling Laws for Neural Language Models* (Kaplan et al., 2020) | *Training Compute-Optimal Large Language Models* (Hoffmann et al., 2022) | `effect_size_disagreement` | Both estimate compute-optimal power laws, but Kaplan et al. estimate $N \propto C^{0.73}, D \propto C^{0.27}$ whereas Hoffmann et al. estimate $N \propto C^{0.50}, D \propto C^{0.50}$ (70B Chinchilla outperforming 280B Gopher). |

## 2. Prompting Strategies & Experimental Results

All three prompting strategies received the **exact same Paper A and Paper B texts** (`Title`, `Year`, and extracted `Abstract`) with the six canonical `conflict_type` definitions and strict JSON output instructions (`conflicting_claim`, `conflict_type`, `explanation` in 2–4 sentences):

1. **`zero_shot`**: Direct instruction defining the six conflict types and requesting JSON output.
2. **`few_shot`**: Adds two worked examples (`definition_scope_mismatch` from ICU clinical trials and `methodological_disagreement` from long-document sparse attention) demonstrating single-sentence `conflicting_claim` phrasing and category boundaries.
3. **`structured_comparison`**: Instructs the model to populate intermediate comparison fields (`shared_question`, `paper_a_position`, `paper_b_position`, `divergence_reason`) before emitting `conflicting_claim`, `conflict_type`, and `explanation`.

### Results on Abstracts Alone (`gemini-3.5-flash-lite`, `outputs/abstracts/`)

| Pair ID | Strategy | Gold Type | Predicted Type | Type Match | Claim Match | Expl. Score (1–5) |
| --- | --- | --- | --- | --- | --- | --- |
| `kumar-pair1` | `zero_shot` | `replication_failure` | `contradictory_results` | No | Yes | 3 |
| `kumar-pair1` | `few_shot` | `replication_failure` | `methodological_disagreement` | No | Yes | 3 |
| `kumar-pair1` | `structured_comparison` | `replication_failure` | `replication_failure` | **Yes** | Yes | 4 |
| `kumar-pair2` | `zero_shot` | `methodological_disagreement` | `methodological_disagreement` | **Yes** | Partial | 4 |
| `kumar-pair2` | `few_shot` | `methodological_disagreement` | `methodological_disagreement` | **Yes** | Yes | 4 |
| `kumar-pair2` | `structured_comparison` | `methodological_disagreement` | `definition_scope_mismatch` | No | Yes | 3 |
| `kumar-pair3` | `zero_shot` | `effect_size_disagreement` | `contradictory_results` | No | Partial | 3 |
| `kumar-pair3` | `few_shot` | `effect_size_disagreement` | `effect_size_disagreement` | **Yes** | Yes | 3 |
| `kumar-pair3` | `structured_comparison` | `effect_size_disagreement` | `effect_size_disagreement` | **Yes** | Partial | 4 |

- **Strategy comparison (abstracts):** `zero_shot` achieved **1/3** type accuracy (avg. explanation **3.3/5**) and twice wrote two-sided meta-summaries instead of a single disputed claim (`Partial`). `few_shot` improved to **2/3** (avg. **3.3/5**) with cleaner claims, while `structured_comparison` also scored **2/3** with the highest explanation quality (avg. **3.7/5**).
- **Sections ablation (`outputs/sections/`):** Providing the abstract plus up to 5 high-signal PDF pages (`max_chars=8,500`) lifted `conflict_type` accuracy from **5/9 (55.6%)** to **9/9 (100%)** across all three strategies.

## 3. Failure Case Analysis

1. **Category Drift in `kumar-pair2` (`structured_comparison`, abstracts):** The model predicted `definition_scope_mismatch` instead of `methodological_disagreement`. Inspection of the JSON output shows that `paper_b_position` correctly identified *"nonlinear or discontinuous evaluation metrics,"* yet the final `explanation` drifted to *"nonlinear metric definitions"* and *"differing definitions and measurement frameworks regarding what constitutes an emergent capability."* Because `structured_comparison` emphasized reframing how emergence is defined, it latched onto the word *"definitions"* in `definition_scope_mismatch` instead of treating metric selection as experimental methodology.
2. **Missing Quantitative Framing & Hallucination in `kumar-pair3` (`zero_shot` & `few_shot`, abstracts):** `zero_shot` predicted `contradictory_results` because Kaplan's abstract recommends *"very large models on a relatively modest amount of data"* while Hoffmann's abstract states *"model size and the number of training tokens should be scaled equally"*—and never mentions Kaplan et al. or numerical exponents. Without power-law exponents, the divergence looks binary rather than an effect-size difference. Meanwhile, `few_shot` got the type right but hallucinated *"Both papers agree that ... many existing models are undertrained"*, falsely projecting Hoffmann's critique onto Kaplan.
3. **Few-Shot Anchor Bias in `kumar-pair1` (`few_shot`, abstracts):** Worked Example 2 illustrated `methodological_disagreement` on a re-evaluated benchmark; combined with Rendle et al.'s mention of *"proper hyperparameter selection,"* this biased `few_shot` away from `replication_failure`.

## 4. Can Scientific Conflicts Be Identified from Abstracts Alone?

**Only partially.** Abstracts often reveal *that* two papers disagree (e.g., Rendle et al. explicitly state they revisit NCF, and Schaeffer et al. critique emergent abilities), yet abstracts alone yielded only **5/9** category accuracy and lacked the concrete evidence needed for faithful explanations:
- **`kumar-pair1`**: Abstracts omit the datasets (`MovieLens 1M`, `Pinterest`), ranking metrics (`HR@10`, `NDCG@10`), and specific `NeuMF` results in He et al. Section 4 / Table 3 and Rendle et al. Table 1.
- **`kumar-pair2`**: Abstracts omit which metrics produce emergence (`Multiple Choice Grade`, `Exact String Match`), the `>92%` BIG-Bench statistic (Fig. 5), and the continuous `Brier Score` comparison (Fig. 6).
- **`kumar-pair3`**: Abstracts omit the actual power-law exponents ($0.73/0.27$ vs. $0.50/0.50$) and Hoffmann et al.'s diagnosis (Kaplan's fixed cosine schedule and omission of embedding parameters).

Notably, even our simple heuristic page selector in `sections` mode boosted type accuracy to **9/9 (100%)** and eliminated the `kumar-pair3` hallucination, **but still missed** Kaplan's Eq. 6.1 / Table 6 (pp. 16, 20) and Hoffmann's Table 2 (p. 8). Retrieving exact evidence tables, equations, and cross-paper passages is precisely what **RAG in Assignment 2** will address.

## 5. AI Coding Assistant Disclosure

Google Antigravity (Gemini 4 Hydrogen) was used to scaffold the Python package (`src/`), PDF extraction and evaluation scripts, unit tests (`tests/test_pipeline.py`), and HTML-to-PDF formatting for this report. All paper pairs, gold-label JSON files, API runs (`gemini-3.5-flash-lite`), failure analyses, and manual 1–5 scores were verified by the author.
