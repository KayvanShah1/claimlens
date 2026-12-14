# Technical decisions

The assessment asks whether a supplied document supports an AI answer. ClaimLens separates claim decomposition, evidence retrieval and verification so that failures can be attributed to the appropriate stage rather than reduced to a single answer score.

| Decision | Selected approach | Rationale |
| --- | --- | --- |
| Claim extraction | Structured contextual LLM output; sentence baseline | Preserve atomic assertions, subjects and qualifiers while keeping a local path |
| Raw reference | Direct evidence | Avoid mandatory ingestion or retrieval for the core assessment |
| Indexed reference | Document-scoped dense + BM25, native RRF | Combine lexical and semantic matches without crossing policy boundaries |
| Storage | Embedded LanceDB | Persistent vector and full-text search without a hosted database |
| Primary verifier | Structured Groq responses | Highest reviewed-claim accuracy in the recorded comparison |
| Local verifier | MiniLM INT8 ONNX | Credential-free CPU inference with lower latency |
| Evidence selection | Focused original sentences for local NLI | Whole passages introduced distracting context in experiments; applied to raw and indexed references |
| Citation validation | Application-owned excerpt checks | Reject generated citations not present in a candidate passage |
| Evaluation | Reviewed labels plus optional G-Eval | Measure extraction separately from semantic verdicts |

## Correctness boundaries

Extraction retains the answer and checks that each source excerpt occurs in it. This catches invented excerpts, not every semantic change during rewriting. The customer question supplies context, never reference evidence.

For indexed references, both search paths are constrained by canonical document ID and hash. Search text includes heading context; cited evidence uses original passage text. RRF scores rank candidates, not entailment. The default top ten is retained because additional probes needed evidence at ranks three and five.

The verifier distinguishes positive support, contradiction and absence of sufficient evidence. Ambiguity or invalid verification output can require review. Local NLI uses entailment and contradiction thresholds of 0.75; conflicting high scores require review. An answer with no factual claims receives a null groundedness score, not automatic success.

## Reliability and trade-offs

Structured hosted extraction and verification performed best on the reviewed examples but add network latency, provider limits and privacy considerations. Credential/model rotation handles exercised provider failures; auto mode can fall back to local inference. Invalid verification citations are isolated per claim, while invalid extraction excerpts can fail the extraction stage.

The local model is faster but sensitive to wording, qualifiers and evidence selection. It ranks distinct sentences by Jaccard similarity of stemmed term sets for both raw and indexed references, including a single candidate. It scores the first two when available, with no minimum overlap filter. This preserves a chance to detect a genuine conflict even after an exact match. It can also surface an unrelated exclusion, as in the [standalone false conflict](EVALUATION.md#standalone-false-conflict), or miss evidence spread across sentences. Its confidence is not a calibrated probability of policy correctness. DeBERTa did not consistently outperform MiniLM. The corpus is small enough for exhaustive cosine search; ANN and additional reranking are not justified by the current measurements.

## What to change next

Improve atomic decomposition and condition carry-forward, then evaluate on unseen examples across multiple runs. Add reviewed ambiguous and missing-required-fact cases. For production, separately address policy versioning, privacy, monitoring, human review and calibration. See [evaluation](EVALUATION.md) for evidence behind these decisions.

For implementation details, see [Architecture and System Design](https://github.com/KayvanShah1/claimlens/wiki/Architecture-and-System-Design) and [Claim Extraction and Groundedness Verification](https://github.com/KayvanShah1/claimlens/wiki/Claim-Extraction-and-Groundedness-Verification).
