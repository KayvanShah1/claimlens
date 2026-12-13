# Evaluation results and failure cases

[All reports](README.md) · [Ablations](ablations.md) · [Component checks](components.md)

**The verifier got 23/23 reviewed IKEA claims right. The extractor produced 22 claims and made two substantive errors.** One answer merged two restrictions. Another lost a condition that limits when its refund claims apply. Neither error changed the fraction of supported claims.

## How the evaluation works

The [evaluator](../../evals/src/evals/evaluator.py) makes two passes over each example.

1. **Reviewed claims.** Supply the manually written claims directly to the verifier. Indexed examples use the document ID and pinned SHA-256 to select and check the reference. This isolates verification from extraction.
2. **End to end.** Supply the question and original answer. The checker extracts claims, retrieves evidence for indexed references and assigns verdicts. G-Eval optionally compares this extraction with the reviewed claims.

The [metrics implementation](../../evals/src/evals/metrics.py) measures exact extraction with case-folded, whitespace-normalized claim text. It counts duplicates and retains punctuation. Groundedness is the fraction of claims labeled `SUPPORTED`. Mean absolute error (MAE) compares that fraction with the reviewed fraction per answer. All 13 answers had a score. A citation hit requires the expected excerpt to appear in the selected evidence. Only claims with a reviewed excerpt enter that denominator.

## Three handwritten cases

The [assignment set](../../evals/datasets/cases.json) uses inline references and needs no index. Both Groq runs and the offline MiniLM run returned the five expected verdicts. Exact extraction F1 was 1.000 in all three runs.

| Case | What the answer asserts | Expected verdicts in order | Groundedness |
| --- | --- | --- | ---: |
| `supported` | An unopened lamp can be returned with a receipt within 30 days. | Supported | 100% |
| `unsupported` | A returned lamp earns 100 loyalty points. | Unsupported | 0% |
| `mixed` | Returns within 30 days, free return shipping and a refund in 48 hours. | Supported, contradicted, unsupported | 33.33% |

The local DeBERTa comparison got 3/5. In `mixed` it marked the 30-day rule unsupported and the absent refund timing contradicted. The independent [wording probe](components.md#quantized-onnx-inference) also shows why passing the three examples does not establish robustness.

## Thirteen IKEA cases

The [IKEA set](../../evals/datasets/ikea_cases.json) covers seven source documents. It contains 11 supported, seven contradicted and five unsupported claims. There are no reviewed `NEEDS_REVIEW` examples in this set. The last three cases each mix all three labeled outcomes.

| Run | Reviewed correct | Accuracy | Macro F1 | Citation hits | Exact extraction F1 | G-Eval mean | Groundedness MAE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Groq | 23/23 | 100% | 1.000 | 18/18 | 0.667 | — | 0.000 |
| Groq with G-Eval | 23/23 | 100% | 1.000 | 18/18 | 0.667 | 0.915 | 0.000 |
| Offline MiniLM INT8 | 19/23 | 82.61% | 0.813 | 14/18 | 0.636 | — | 0.167 |
| Offline DeBERTa FP32 | 18/23 | 78.26% | 0.601 | 13/18 | 0.636 | — | 0.154 |

Macro F1 averages over the union of observed and expected classes. DeBERTa predicted `NEEDS_REVIEW` once, which adds a fourth class with zero F1. Its lower groundedness MAE than MiniLM coexists with fewer correct verdicts because the metric only counts supported claims.

| Extraction | Exact matches | Produced | Expected | Precision | Recall | Cases with expected verdict sequence |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Groq, both runs | 15 | 22 | 23 | 68.18% | 65.22% | 12/13 |
| Sentence splitting with MiniLM | 14 | 21 | 23 | 66.67% | 60.87% | 8/13 |
| Sentence splitting with DeBERTa | 14 | 21 | 23 | 66.67% | 60.87% | 7/13 |

The last column compares ordered verdicts, including the number of claims. A matching sequence can still hide lost context. The judged Groq run scored 1.0 on 11 answers and 0.4 and 0.5 on the other two. Its mean of 0.915 is a rubric score, not the fraction of correct claims.

### Per-case results

S = supported, C = contradicted, U = unsupported, R = needs review. Each sequence follows the answer's claim order. The expected column also gives the Groq verdicts **on reviewed claims**. The two local columns use those same claims. The final two columns use Groq's **own extraction** in the judged run. Document numbers have the prefix `IKEA-US-`.

| Case | Doc | Expected / Groq reviewed | MiniLM reviewed | DeBERTa reviewed | Groq end to end | G-Eval |
| --- | --- | --- | --- | --- | --- | ---: |
| `unopened_return_window` | 009 | S | S | R | S | 1.0 |
| `opened_return_window` | 010 | S | S | S | S | 1.0 |
| `planning_studio_return` | 010 | C | C | C | C | 1.0 |
| `planning_studio_prohibition` | 010 | S S | S S | S S | S | **0.4** |
| `return_loyalty_points` | 010 | U | U | U | U | 1.0 |
| `custom_countertop_context` | 009 | C | C | C | C | 1.0 |
| `return_shipping_exception` | 135 | S S | S S | S S | S S | 1.0 |
| `refund_processing_time` | 011 | S | S | S | S | 1.0 |
| `digital_gift_cards` | 174 | S C | U U | U U | S C | 1.0 |
| `assembly_service` | 108 | C U | C U | C U | C U | 1.0 |
| `afterpay_schedule` | 154 | S C U | C U U | C S U | S C U | 1.0 |
| `cancellation_after_shipment` | 135 | C S U | C S U | C S U | C S U | **0.5** |
| `store_mobility_aids` | 011 | U S C | U S C | U S C | U S C | 1.0 |

### Where extraction failed

**`planning_studio_prohibition` — two independent restrictions became one.** The answer ruled out returns at both a Planning Studio and a Pick Up Point. The extractor kept the joint sentence. A reviewer could no longer inspect each location independently. Both restrictions had rank-one evidence. One supported claim out of one and two out of two both yield 100% groundedness.

**`cancellation_after_shipment` — the condition was lost.** The first claim retained cancellation after shipment. The second became “IKEA refunds the product price too.” The third became “The refund is issued within 24 hours of cancellation.” Both should have retained the post-shipment restriction. The labels still followed C, S, U, so groundedness stayed at 33.33%.

A different issue explains part of the exact-match gap. In `afterpay_schedule` the extractor omitted the final periods on three otherwise matching claims. Exact matching counted zero of the three, while G-Eval scored the answer 1.0. G-Eval uses the same provider family as extraction. Its scores are useful diagnostics and can [vary across replays](ablations.md#6-does-the-judge-change-the-result).

### Did retrieval provide enough evidence?

A read-only check joined the recorded candidate IDs to their stored passage text. For each reviewed claim with expected evidence, it located the first candidate containing that exact excerpt.

| Measure | Result |
| --- | ---: |
| Expected excerpt at rank one | 17/18 (94.44%) |
| Expected excerpt by rank two | 18/18 (100%) |
| Expected excerpt by rank ten | 18/18 (100%) |
| Candidate count per reviewed claim | 5–10 |
| Candidates outside the requested document in the four expanded runs | 0 |

Only `custom_countertop_context` needed rank two. All six expected excerpts in the three new cases ranked first. The five unsupported claims have no expected excerpt, so this check cannot establish evidence absence for them. Two [additional probes](ablations.md#5-eight-additional-probes) required ranks three and five.

Both local models missed gift-card expiry and reloadability, the timing of the first Afterpay payment and the frequency of later payments. DeBERTa also flagged the unopened return window for review. These errors occurred despite retrieval finding the expected passages. The local sentence selector can omit a useful sentence, and the model can misclassify a correct excerpt.

## Latency and token usage

Checker times in milliseconds measure extraction plus verification per answer, including retrieval. They exclude the separate reviewed-claim pass and optional judge. Token counts use input / output order and include both checker passes. The judge has its own counter. A dash indicates no provider calls for that column.

| Dataset and run | Mean | p50 | p95 | Checker tokens | Judge tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Assignment · MiniLM | 150 | 11 | 392 | — | — |
| Assignment · DeBERTa | 30 | 20 | 51 | — | — |
| Assignment · Groq | 2,274 | 1,909 | 3,231 | 9,421 / 2,844 | — |
| Assignment · Groq with G-Eval | 2,739 | 2,579 | 3,640 | 9,421 / 2,803 | 1,851 / 620 |
| IKEA · MiniLM | 54 | 42 | 100 | — | — |
| IKEA · DeBERTa | 119 | 113 | 205 | — | — |
| IKEA · Groq | 2,979 | 2,469 | 4,633 | 132,833 / 16,331 | — |
| IKEA · Groq with G-Eval | 2,815 | 2,641 | 4,016 | 133,210 / 16,810 | 8,772 / 2,766 |

The judged IKEA run used **141,982 input and 19,576 output tokens** in total. Its average checker time comprised about 964 ms for extraction, 33 ms for retrieval and 1,818 ms for Groq verification. The entire CLI run took 78.02 s with judging and 66.79 s without it. Independent requests and initialization vary, particularly with three examples. These timings do not imply that adding a judge makes checking faster.

## Failed attempts and next check

One diagnostic run completed only ten of thirteen cases. The model wrapped a valid gift-card quote in extra quotes, inserted a subject into an Afterpay source excerpt and cited an answer as evidence for wheelchair reservations. The partial run is excluded from the main tables. The [citation checks](components.md#verdict-aggregation-and-citation-checks) now isolate invalid verification citations. No failed verdict was removed from the completed runs.

The next experiment should hold the 23 reviewed claims and retrieved passages fixed, run extraction repeatedly, and check whether each location is separately verifiable and each refund claim retains its condition. Add unseen examples of both patterns before drawing conclusions about a prompt change.

## Source records

Under `var/validation/verifiers-13/`, the assignment rows use `verified-core.json`, `verified-core-judge.json`, `verified-core-offline.json` and `expanded-assignment-deberta.json`. The IKEA rows use `expanded-checked.json`, `expanded-final-judge.json`, `expanded-ikea-offline.json` and `expanded-ikea-deberta.json`. CLI wall times came from the timed runs. `expanded-inspected-nojudge.json` contains the incomplete diagnostic attempt. The completed unjudged run preceded the final per-claim citation guard. The judged run included it.
