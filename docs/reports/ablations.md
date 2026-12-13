# What changed the results?

[All reports](README.md) · [Component checks](components.md) · [Final evaluation](evaluation.md)

The largest improvement for local verification came from **selecting relevant sentences before scoring**. On the same 14 reviewed claims, MiniLM went from 4 correct with whole retrieved chunks to 12 with selected sentences. Groq classified all 14 correctly from retrieved evidence. The full-document Groq run could not process one long FAQ.

These experiments used several versions of the examples. Compare rows within the same experiment. A changed denominator, prompt, provider route or evidence representation limits what can be inferred across experiments.

## 1. How the cases changed

| Stage | Cases | Reviewed claims | Purpose |
| --- | ---: | ---: | --- |
| Early handwritten set | 5 | 7 | Included a customized-sofa context case and an unopened-lamp condition case. |
| Current handwritten set | 3 | 5 | The [brief](../brief.md) asks for supported, unsupported and mixed answers. |
| Initial IKEA set | 8 | 9 | Counted the two prohibited return locations as one claim. |
| Revised IKEA set | 8 | 10 | Split the location rule into two independently verifiable claims. Used for the bypass test. |
| Verifier comparison | 10 | 14 | Clarified return eligibility and extended coverage to gift cards and assembly. |
| Expanded IKEA set | 13 | 23 | Added three three-claim answers about Afterpay, cancellation after shipment and store mobility aids. |

The early five-case run used Groq extraction and local ONNX verification. It scored 6/7 with and without the judge, macro F1 0.867 and groundedness MAE 0. The customized-sofa claim was labeled unsupported instead of contradicted. Both labels contribute zero to groundedness. The early eight-case runs scored 3/9 and 3/10 respectively. Changing the expected granularity affected the denominator. The current three-case result cannot establish that the earlier sofa failure has been fixed.

## 2. Should the checker bypass hybrid retrieval?

The eight cases referred to four distinct documents. This paired comparison held the documents, ten reviewed claims, saved Groq extractions, extraction times, MiniLM model and 0.75 thresholds fixed. The baseline passed each full Markdown reference through the model's windowing logic. The other path scored document-scoped hybrid results. Neither used the later sentence selection step.

| Evidence input | Correct | Macro F1 | Supported recall | Citation hits | Groundedness MAE | Mean checker time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Full Markdown | 1/10 | 0.063 | 0/7 | 6/9 | 0.500 | 1,402 ms |
| Hybrid chunks | 3/10 | 0.292 | 0/7 | 6/9 | 0.500 | 1,315 ms |

Eight predictions changed. Hybrid retrieval corrected the invented loyalty points and the custom countertop claim. It still missed all seven supported claims. The expected passage could be present while a different passage supplied a stronger contradiction score. The identical extraction F1 of 0.700 follows from reusing the same extractions. These measurements support keeping hybrid search and examining how its output reaches the verifier.

## 3. How much text should local NLI see?

The next experiments used 14 reviewed claims from ten cases and eight separate probes. A is `cross-encoder/nli-MiniLM2-L6-H768` INT8. B is `cross-encoder/nli-deberta-v3-base` FP32. Each row reports correct verdicts. The time columns show the recorded mean per reviewed claim on the ten-case set, excluding extraction.

| Input to local NLI | A, main | B, main | A, extra | B, extra | A mean | B mean |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Whole retrieved chunks with heading context | 4/14 | 7/14 | 2/8 | 5/8 | 336.7 ms | 2,253.8 ms |
| One selected sentence | 12/14 | 12/14 | 3/8 | 3/8 | 11.5 ms | 41.6 ms |
| Two selected sentences from original passages | 12/14 | 11/14 | 5/8 | 4/8 | 33.5 ms | 41.9 ms |
| Manually supplied reference excerpt only | 10/12 | 11/12 | 3/7 | 3/7 | 7.6 ms | 43.4 ms |

The last row removes retrieval and sentence selection. It excludes unsupported claims because those have no reference excerpt. MiniLM still missed both gift-card statements with the expected excerpts supplied directly. DeBERTa still missed gift-card expiry. This isolates a limitation in local inference.

The current [local evidence selector](../../src/claimlens/verification/evidence.py) ranks distinct sentences by overlap of stemmed terms. It keeps up to two from multiple candidates so conflicting evidence can survive. With one candidate the checker scores the passage directly. The second sentence improved both models on the extra probes but cost DeBERTa one correct verdict on the main set. Whole chunks also took much longer to score. Single-run timings depend on context length and initialization.

**Heading context.** In the ten-case local runs, switching from heading-enriched search text to original passage text left reviewed accuracy at 12/14 and lowered end-to-end groundedness MAE from 0.250 to 0.150. The short countertop response moved from false support to unsupported. The expected verdict was contradicted. Search still uses the heading context. Citations use the source passage.

## 4. Groq on passages or the full policy?

The C and D comparison used GPT-OSS-120B on the same 14 reviewed claims. C received hybrid retrieval results. D received the complete document. The rows use `fixed-C-ikea` and `fresh-D-ikea` so the recorded model is the same. The input and output columns count provider tokens for these verifier calls only.

| Route | Correct / attempted | Cited excerpt hits | Mean per claim | p95 | Input | Output |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| C · retrieved evidence | 14/14 | 12/12 | 1,005 ms | 1,206 ms | 34,923 | 3,565 |
| D · full Markdown | 13/14 | 11/12 | 1,018 ms | 1,333 ms | 38,102 | 3,195 |

The full FAQ for `refund_processing_time` exceeded the provider request limit (HTTP 413). All 13 completed D predictions were correct. The failed request remains in the denominator, and its missing token usage limits the cost comparison. An earlier full-text attempt on GPT-OSS-20B also failed on that case. The result supports using scoped passages for long policies. It does not show that full text produced a worse semantic judgment on the completed requests.

Earlier C and D runs also encountered authentication failures and non-verbatim citations. Those incomplete attempts are excluded from the matched-model comparison. The client now rotates on HTTP 401, and the checker validates quotes against individual passages.

## 5. Eight additional probes

These probes tested generalization within the same corpus. Some topics later entered the expanded set. They are excluded from the main accuracy denominator. A and B use two sentences from original passages. C uses Groq on original retrieved passages. S means supported, C in a verdict cell means contradicted, and U means unsupported.

| Probe | Document | Expected excerpt rank | Expected | MiniLM | DeBERTa | Groq |
| --- | --- | ---: | --- | --- | --- | --- |
| Shipping fees refunded after shipment | 135 | 1 | C | C | C | C |
| Delivery to PO boxes | 135 | 3 | C | C | U | C |
| No replacement of stolen gift-card balance | 174 | 1 | S | U | U | S |
| One mattress exchange within 90 days | 009 | 1 | S | S | S | S |
| Direct Taskrabbit booking requires prepayment | 108 | 5 | C | U | S | C |
| Digital gift-card purchase is refundable | 174 | 1 | C | C | C | C |
| $25 voucher for a missed assembly appointment | 108 | — | U | U | U | U |
| Gift-card balance can be checked by phone | 174 | 1 | S | U | U | S |
| **Correct** | | | | **5/8** | **4/8** | **8/8** |

The two lower-ranked excerpts explain why the default retrieval limit remains ten. Cutting it to two would have omitted both expected excerpts despite covering the entire final IKEA evaluation set. Groq on full text also got 8/8 in a separate run split between GPT-OSS-20B and Qwen. That run changed the model as well as the input.

## 6. Does the judge change the result?

With a local checker, Groq can independently label reviewed claims. With Groq verification, `--judge` runs extraction G-Eval only. This avoids measuring verdict agreement with the same verifier.

| Saved run | Reviewed accuracy | Exact extraction F1 | Original G-Eval | G-Eval replay |
| --- | ---: | ---: | ---: | ---: |
| Three handwritten examples, Groq | 5/5 | 1.000 | 1.000 | 1.000 |
| Ten IKEA examples, Groq | 14/14 | 0.815 | 0.840 | 0.910 |
| Ten IKEA examples, local | 12/14 | 0.815 | 0.920 | 0.920 |

The replays rescored saved extractions. The Groq countertop extraction went from 0.2 to 1.0. Two local case scores moved in opposite directions while the mean stayed fixed. Judge instructions were refined during development, so a replay difference cannot be attributed solely to sampling. In the local run, the separate Groq verdict judge reached macro F1 1.000 against the reviewed labels and Cohen's κ 0.767 against MiniLM.

## Source records

- `var/validation/` contains `evaluation-{no-judge,judge}.json`, `ikea-indexed-initial-9claims.json`, `ikea-indexed-evaluation.json` and `ikea-retrieval-comparison.json`. The last file holds the paired bypass results.
- `var/validation/verifiers-13/` contains `results.json`, `ikea.json`, `extra.json`, the `A-*` and `B-*` scoring runs, `fixed-C-*`, `fixed-D-*`, `fresh-D-ikea.json`, `verified-local.json`, `passages-*` and `replay-*`. The directory includes early experiments with fewer than 13 cases.
- [Expanded evaluation](evaluation.md) reports the later 23-claim runs. No threshold was changed to match an example.
