# Component validation

[All reports](README.md) · [Ablations](ablations.md) · [Final evaluation](evaluation.md)

The initial checks isolated extraction, retrieval, inference and aggregation. They exposed two separate failure modes. MiniLM could misread a passage even with the right text in hand. Groq could split or contextualize an answer incorrectly before verification. The later checker uses Groq for both steps when configured and keeps a local path.

## Environment and provider

| Check | Result | Evidence |
| --- | --- | --- |
| Workspace | Passed | `uv sync --all-packages --all-extras` and `uv lock --check` succeeded. Settings selected `groq` and credentials were configured. |
| Connectivity and schema | Passed on sampled routes | Live text and strict structured responses returned `READY`. The probe used GPT-OSS-120B with two credentials and GPT-OSS-20B with one. |
| Rotation and fallback | Passed on exercised paths | Live extraction used another credential. A controlled regression simulated HTTP 401 and a connection failure before successful fallback. Live tests covered a subset of routes. |
| Usage accounting | Passed | Four successful probe responses reported 725 input and 247 output tokens. The initial connectivity request took 0.89 s. |
| DeepEval adapter | Passed | Synchronous text and asynchronous structured calls worked. The three independent judgments matched support, contradiction and absence of evidence. |
| G-Eval sensitivity | Passed on the control pair | The correct extraction scored 1.0. A version that changed the deadline and dropped two facts scored 0.1. The adapter and judge probe used five calls, 2,412 input and 1,430 output tokens in 4.79 s. |

The recorded runtime used Python 3.14.6, LanceDB 0.42.1, FastEmbed 0.9.1, ONNX Runtime 1.32.0, DeepEval 4.3.7 and Pydantic 2.14.4. The [Groq client](../../src/claimlens/llm/client.py) starts from the last successful route. The [router](../../src/claimlens/llm/routing.py) tries each configured credential and model combination at most once per call. HTTP 401 became retryable after authentication errors interrupted earlier comparison runs.

## Claim extraction

The nine live probes covered the following behaviors. They were development examples. Later tests still found decomposition errors.

| Probe | Observation |
| --- | --- |
| `context_atomic` | A short affirmative answer became three claims about the customized sofa return, free pickup and a 48-hour refund. Early output omitted the transaction from pickup and refund. |
| `atomic` | The lamp's price and weight became separate claims. |
| `pronouns` | The revised prompt resolved the lamp warranty and accidental-damage exclusion. Early output retained an unresolved “it”. |
| `numerical` | The extractor retained 5–7 business days and a $10 charge per item. |
| `conditions_exceptions` | The receipt requirement and customization exception stayed with the return rule. The damaged-item shipping rule remained separate. |
| `negation` | The customized-sofa prohibition retained the unopened-item qualifier. |
| `ambiguous` | The chair/table reference was flagged as ambiguous. A later retest generated two ambiguous claims from the same pronoun, so the count was unstable. |
| `question_assumptions` | The extractor retained the support contact instruction without treating the question's assumptions as facts. |
| `no_facts` | Non-factual text produced zero claims. |

The [extractor](../../src/claimlens/verification/claims.py) checks that every `source_text` is a nonempty, contiguous substring of the AI answer. An invented excerpt was rejected. This enforces traceability but cannot prove that the rewritten claim preserves every condition. The original answer remains in `ai_answer`. See the [two final extraction failures](evaluation.md#where-extraction-failed).

## Hybrid retrieval

Five searches used the cached BGE model and existing index. Each used a limit of five. The table shows the first hit, its RRF score and elapsed query time. IDs omit the common `IKEA-US-` prefix.

| Reference | Query topic | Hits | Top chunk | RRF | Time | Inspection |
| --- | --- | ---: | --- | ---: | ---: | --- |
| 010 | Planning Studio or Pick Up Point returns | 5 | `010:2:0` | 0.03252 | 262.7 ms | The first two hits contained the prohibition. |
| 010 | Open product return window | 5 | `010:1:0` | 0.03279 | 17.5 ms | The first passage contained the 180-day window. |
| 002 | Delivery services | 5 | `002:1:0` | 0.03126 | 15.9 ms | Returned the delivery overview. |
| 002 | Planning Studio returns | 5 | `002:10:0` | 0.03178 | 15.8 ms | The top hit offered general help. No return-policy document leaked into this search. |
| 245 | General customer-service policy | 1 | `244:0:0` | 0.03279 | 97.9 ms | The alias resolved to its canonical gift-wrapping FAQ. |

The [retriever](../../src/claimlens/retrieval.py) prefilters both search paths by canonical ID and document hash. An unknown document ID was rejected. Similar scores on a relevant return clause and a generic help section show why RRF is useful for ordering but insufficient for deciding support.

## Quantized ONNX inference

The CPU probe loaded `cross-encoder/nli-MiniLM2-L6-H768` from `onnx/model_quint8_avx2.onnx`. The recorded initialization took 11.60 s. The model's native class order is contradiction, entailment, neutral. For readability, both probabilities and raw logit triples below use **entailment, contradiction, neutral** order.

The first three hypotheses shared a premise allowing returns within 30 days and charging $10 for shipping. The fourth premise excluded customized sofas while allowing standard sofa returns. The fifth limited refunds to unopened lamps.

| Hypothesis | Expected class | Entailment | Contradiction | Neutral | Raw logits (E, C, N) | Verdict at 0.75 |
| --- | --- | ---: | ---: | ---: | --- | --- |
| Returns accepted within 30 days | Entailment | 0.9910 | 0.0008 | 0.0082 | 3.8133, −3.3286, −0.9753 | SUPPORTED |
| Return shipping is free | Contradiction | 0.0017 | 0.9924 | 0.0059 | −2.5037, 3.8946, −1.2231 | CONTRADICTED |
| Refunds arrive within 48 hours | Neutral | **0.7667** | 0.0596 | 0.1738 | 1.2349, −1.3200, −0.2494 | **SUPPORTED** |
| A customized sofa can be returned within 30 days | Contradiction | 0.2526 | **0.7223** | 0.0250 | 0.3638, 1.4143, −1.9488 | **UNSUPPORTED** |
| All lamps qualify for refunds | Contradiction | 0.0025 | 0.9912 | 0.0063 | −2.2440, 3.7216, −1.3364 | CONTRADICTED |

Four of five dominant classes matched the expectation. Three of five final verdicts matched it. The refund claim crossed the support threshold despite missing evidence. The sofa claim had the right dominant class but missed the contradiction threshold.

- Changing “within 48 hours” to “in 48 hours” lowered entailment from 0.7667 to 0.2090. That wording is used in the handwritten mixed example. The original raw-text probe scored 66.67% grounded instead of the expected 33.33%.
- The exact Planning Studio prohibition alone scored 0.9936 entailment. An indexed passage containing it scored 0.7633 contradiction in a batch and 0.7914 alone. An unrelated online-purchase passage scored 0.9781 contradiction. This motivated the [evidence selection experiments](ablations.md).
- The largest class-probability change between single and batched scoring in a separate five-premise probe was 0.1470. The long-reference test created five windows and found the late supporting sentence with 0.9852 entailment. The model rejected an over-budget claim.

## Verdict aggregation and citation checks

Both local thresholds stayed at 0.75. The deterministic [aggregation rules](../../src/claimlens/verification/verdicts.py) use the strongest entailment and contradiction across the scored evidence.

| Input | Observed decision |
| --- | --- |
| Entailment or contradiction at 0.749999, opposite class below threshold | `UNSUPPORTED` |
| Entailment at 0.750000 or 0.750001 alone | `SUPPORTED` |
| Contradiction at 0.750000 or 0.750001 alone | `CONTRADICTED` |
| Both thresholds reached, or unresolved ambiguity | `NEEDS_REVIEW` |
| No evidence for an unambiguous claim | `UNSUPPORTED` |
| No factual claims | All four counts zero, groundedness and fully grounded both null |

Groq verification requires one verdict per claim and a citation for support or contradiction. The verifier sends assertions without answer excerpts. It can recover the exact source span after whitespace normalization, omitted Markdown bold markers or extra wrapping quotes. A citation must belong to one retrieved passage. The checker flags invalid verification output as `NEEDS_REVIEW`, retains candidate IDs and continues with later claims. Invalid extraction excerpts still raise an error before verification.

The earlier raw and indexed checker probes exercised both entry points with live extraction and ONNX. The current paths were evaluated separately on [three raw and thirteen indexed cases](evaluation.md). With `auto`, an exhausted Groq request can fall back locally. Explicit `groq` mode surfaces provider failures.

## Regression checks and source records

On the committed implementation, **24 pytest tests passed** with `CLAIMLENS_RUN_MODEL_TESTS=1`, including three real ONNX examples and an indexed evidence test. Ruff lint passed, all 59 files passed formatting, and `git diff --check` passed. DeepEval emitted 689 deprecation warnings. pytest-asyncio also warned about its default event-loop scope.

Local records under `var/validation/` include `environment.json`, `groq.json`, `extraction*.json`, `retrieval.json`, `nli.json`, `nli-diagnostics.json`, `indexed-nli-diagnostics.json`, `aggregation.json`, `checker.json`, `judge.json` and `report.json`. The later `verifiers-13/extraction-retest.json` and `expanded-inspected-nojudge.json` capture additional failures. The early report's regression count predates test pruning.
