# Evaluation

**MiniLM matched 27 of 32 reviewed verdicts (84.38%)** on December 14, 2026. All three original assessment answers passed. The local checker reproduced the fixed top-two baseline from `4fedb67` with sentence selection for both raw and indexed references.

## Datasets and methodology

| Dataset | Answers | Reviewed claims | Reference |
| --- | ---: | ---: | --- |
| [Assessment](../evals/datasets/cases.json) | 3 | 5 | Inline synthetic policies |
| [IKEA](../evals/datasets/ikea_cases.json) | 13 | 23 | Seven indexed policy documents |
| [Standalone regression](../tests/test_nli_integration.py) | 1 | 4 | [Policy](../tests/fixtures/standalone/policy.txt) and [answer](../tests/fixtures/standalone/answer.txt) |

The IKEA set contains 11 supported, seven contradicted and five unsupported claims; it has no reviewed needs-review examples. The evaluator checks pinned reference hashes, verifies the reviewed claims, then runs the complete checker independently. These examples informed development and are not a held-out benchmark.

- Reviewed accuracy and macro F1 compare verifier labels with reviewed labels. Macro F1 includes classes observed in either predictions or labels.
- Exact extraction F1 compares case-folded, whitespace-normalized claim text, retaining punctuation and duplicate counts.
- Citation hit rate measures whether selected evidence contains the expected excerpt, only for claims with reviewed evidence.
- Groundedness is the fraction of claims marked supported. Mean absolute error (MAE) averages the absolute difference from the reviewed fraction, giving each answer equal weight. The reviewed pass uses fixed claims. The end-to-end pass uses the claims extracted from the answer.
- A correct end-to-end verdict sequence requires the expected number of labels in the expected order. It can still miss a change in meaning.
- Checker latency includes extraction, retrieval and verification, excluding the reviewed-claim pass and optional judge.

## Submission results

| MiniLM INT8 | Correct reviewed claims | Correct end-to-end verdict sequences | Reviewed groundedness MAE | End-to-end groundedness MAE |
| --- | ---: | ---: | ---: | ---: |
| Assessment | 5/5 | 3/3 | 0.0000 | 0.0000 |
| IKEA | 19/23 | 8/13 | 0.0641 | 0.1667 |
| Standalone | 3/4 | 0/1 | 0.2500 | 0.2500 |
| **Total** | **27/32** | **11/17** | **0.0637** | **0.1422** |

The reviewed pass had **zero false supports**, one false contradiction, three missed decisions reported as unsupported and one false conflict reported as needs review. Macro F1 was 0.639 across four observed labels, including the predicted review label with no gold examples. In the recorded fixed-candidate comparison, all 24 reviewed excerpts were available, 22 survived sentence selection and 20 appeared in the citations.

### Standalone false conflict

The original synthetic policy stays in `tests/fixtures/standalone/` so the 32-claim comparison remains reproducible. The [IKEA US walkthrough](../README.md#verify-a-standalone-answer) uses separate files in `examples/` and contributes no claims to these results.

| Claim | Expected | Observed with MiniLM |
| --- | --- | --- |
| Unopened products can be returned within 30 days with a valid receipt. | Supported | Needs review |
| Customized products can also be returned. | Contradicted | Contradicted |
| Damaged products qualify for free return shipping. | Supported | Supported |
| Refunds are processed within 48 hours. | Unsupported | Unsupported |

The first claim repeats the policy's 30-day return rule for unopened products with a valid receipt. Shared words such as “products” and “returned” bring the customized-product exclusion into second place. The claim never specifies a customized item. The exclusion applies to a narrower group and can coexist with the general rule.

MiniLM assigned **0.9912 entailment** to the matching sentence and **0.9316 contradiction** to the exclusion. Both exceed 0.75, so the aggregator returned `NEEDS_REVIEW`. Keeping a second sentence lets genuine conflicts surface even when the first is an exact match. The checker does not discard contrary evidence to make this example pass.

The expected first label remains `SUPPORTED`. The other three verdicts were correct, giving 3/4 accuracy but only 1/4 predicted groundedness against 2/4 expected. The regression test marks only this specific result and evidence pair as an expected failure.

### Four missed IKEA claims

The reviewed passage ranked first for each of these claims. Chunk retrieval alone did not resolve sentence selection or interpretation.

| Case and claim | Expected | Observed | What went wrong |
| --- | --- | --- | --- |
| `digital_gift_cards` · digital cards never expire | Supported | Unsupported | MiniLM scored the correct sentence about several card types as neutral without the policy's subject context. |
| `digital_gift_cards` · more money can be added | Contradicted | Unsupported | The selector preferred sentences naming IKEA gift cards over the prohibition on reloading “The Cards” with “additional value”. |
| `afterpay_schedule` · first payment when the order is placed | Supported | Contradicted | The sentence covers both the first and later payments. MiniLM assigned 0.934 contradiction despite the matching first-payment clause. |
| `afterpay_schedule` · three subsequent payments weekly | Contradicted | Unsupported | The same sentence says every two weeks. MiniLM did not identify the incompatible schedules with sufficient confidence. |

Starting from the original IKEA answers, sentence splitting also merged two location restrictions, left the custom countertop unnamed and lost cancellation context. It combined the two Afterpay schedule claims into one sentence.

### Hosted comparison

The unchanged Groq prompts produced 5/5 reviewed assessment verdicts and 23/23 reviewed IKEA verdicts. Ordered end-to-end verdicts matched 3/3 and 13/13 answers respectively, with zero groundedness MAE on both sets. The two sets cover 16 answers. The standalone row above comes from the separate local regression.

Exact IKEA extraction F1 was 0.739 for Groq and 0.636 for sentence extraction. The hosted extractor omitted the post-shipment condition from the product-price and timing claims. Their labels still matched. Model and key rotation occurred during the hosted run, and subsequent responses can vary.

## Historical results

The following December 13, 2026 records predate the extension of sentence selection to single-candidate references. They are retained separately from the submission run.

| Metric | Groq | MiniLM INT8 | DeBERTa FP32 |
| --- | ---: | ---: | ---: |
| Assessment reviewed claims correct | 5/5 | 5/5 | 3/5 |
| IKEA reviewed claims correct | 23/23 | 19/23 | 18/23 |
| IKEA reviewed accuracy | 100% | 82.61% | 78.26% |
| IKEA macro F1 | 1.000 | 0.813 | 0.601 |
| IKEA citation hits | 18/18 | 14/18 | 13/18 |
| IKEA exact extraction F1 | 0.667 | 0.636 | 0.636 |
| IKEA groundedness MAE | 0.000 | 0.167 | 0.154 |
| IKEA mean checker latency | 2,979 ms | 54 ms | 119 ms |
| IKEA p95 checker latency | 4,633 ms | 100 ms | 205 ms |

Groq and MiniLM passed all three assessment examples; their exact extraction F1 was 1.000. The separate judged Groq IKEA run reproduced 23/23 reviewed verdicts, with extraction G-Eval mean 0.915, mean checker latency 2,815 ms and p95 4,016 ms. G-Eval is a rubric-based diagnostic, not accuracy; it uses the same provider family as the extractor.

### Historical end-to-end extraction

| Mode | Exact matches | Produced claims | Reviewed claims | Expected verdict sequence |
| --- | ---: | ---: | ---: | ---: |
| Groq | 15 | 22 | 23 | 12/13 |
| Sentence + MiniLM | 14 | 21 | 23 | 8/13 |
| Sentence + DeBERTa | 14 | 21 | 23 | 7/13 |

Two substantive Groq extraction failures remained:

- Independent restrictions on returns at two types of location were merged into one claim.
- Two refund assertions lost their post-shipment cancellation condition.

Neither changed the groundedness fraction. Exact matching also penalized punctuation-only differences. Consequently, 100% reviewed accuracy and zero groundedness MAE do not establish complete end-to-end correctness.

### Historical retrieval and evidence

The recorded candidate inspection found expected excerpts at rank one for 17/18 evidence-bearing claims and by rank two for 18/18. No candidate crossed the requested document boundary across the four expanded runs. Unsupported claims have no expected excerpt, so this measurement does not prove absence of evidence.

Local models still missed gift-card and payment assertions despite relevant passages being retrieved. Retrieval success and verifier correctness must therefore be measured independently.

A later manual check of the original standalone policy returned 4/4 correct verdicts with Groq and 1/4 with MiniLM (50% and 0% predicted groundedness respectively). The local path had bypassed sentence selection for the single raw-reference candidate. The [standalone regression](#standalone-false-conflict) above records the result after applying sentence selection to raw text.

### Historical experiments and decisions

| Question | Matched comparison | Decision |
| --- | --- | --- |
| Full document or hybrid retrieval? | MiniLM: 1/10 vs 3/10 reviewed claims | Retain scoped hybrid retrieval; improve evidence selection |
| Whole chunks or focused sentences? | MiniLM: 4/14 vs 12/14 | Select focused original sentences for local inference |
| MiniLM or DeBERTa? | Final IKEA set: 19/23 vs 18/23 | Keep MiniLM as the local default |
| Groq on retrieved or full text? | 14/14 vs 13/14 attempted; one full-text request exceeded provider limits | Use retrieved passages for indexed references |
| Smaller top-k? | Two additional probes needed ranks three and five | Retain top ten; no additional reranker yet |

The comparisons use different development subsets; only compare alternatives within a row. The full-text Groq route classified all 13 completed requests correctly. Earlier incomplete provider runs are not part of the final table. Invalid model citations motivated application-owned citation checks.

### Historical usage and latency

| IKEA run | Checker input / output tokens | Judge input / output tokens |
| --- | ---: | ---: |
| Groq without judge | 132,833 / 16,331 | — |
| Groq with judge | 133,210 / 16,810 | 8,772 / 2,766 |
| Local MiniLM | — | — |
| Local DeBERTa | — | — |

Checker token totals include both evaluation passes, unlike checker latency. Initialization and context length affect timing; these are recorded run measurements, not service-level guarantees.

## Reproduction

```bash
uv sync --all-packages
uv run --package evals claimlens-eval --offline
uv run --package evals claimlens-eval --cases evals/datasets/ikea_cases.json --offline
uv run claimlens --reference tests/fixtures/standalone/policy.txt --answer-file tests/fixtures/standalone/answer.txt --offline --json
```

The two evaluator commands print separate JSON reports. Compare the standalone CLI output to the four reviewed labels in the regression test. For the 32-claim total, sum the correct verdicts across all three inputs. For reviewed MAE, use `reviewed_claim_results.groundedness` for each evaluator case and the four standalone claims. The evaluator's `end_to_end_groundedness_mae` includes extraction.

Configure Groq as described in [setup](SETUP.md) and omit `--offline` from the two evaluator commands to repeat the hosted comparison. The optional judge requires the extra dependencies and a separate run.

```bash
uv sync --all-packages --all-extras
uv run --package evals claimlens-eval --cases evals/datasets/ikea_cases.json --judge
```

Indexed runs require the matching local snapshot and index. To compare DeBERTa, override `NLI__MODEL_NAME=cross-encoder/nli-deberta-v3-base` and use the compatible FP32 ONNX filename in `.env`. Restore MiniLM defaults afterward.

The [full model-enabled test run](SETUP.md#tests-and-evaluation) with the optional dependencies installed recorded 27 passes, the one expected standalone failure and no skips.

## Limitations

The sample is small, single-domain and development-informed. Exact text and aggregate score metrics miss semantic decomposition errors. Local inference is wording-sensitive; hosted judging can vary across requests. The checker does not verify omitted required facts or whether a policy is current.

The Wiki contains [Detailed Evaluation Results](https://github.com/KayvanShah1/claimlens/wiki/Detailed-Evaluation-Results), [Experiments and Model Selection](https://github.com/KayvanShah1/claimlens/wiki/Experiments-and-Model-Selection) and [Component Validation and Diagnostics](https://github.com/KayvanShah1/claimlens/wiki/Component-Validation-and-Diagnostics) for per-case evidence and intermediate experiments.
