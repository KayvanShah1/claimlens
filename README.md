# ClaimLens

Claim-level groundedness verification for AI-generated customer-support answers.

An AI assistant can give a convincing answer about a return, refund or warranty while adding a condition the policy never states. ClaimLens checks individual assertions against the supplied reference, distinguishes missing evidence from direct contradictions, and returns the evidence behind each decision.

Built for Safe AI's [Grounded or not assessment](docs/brief.md). The core checker runs on standalone reference text; an indexed IKEA US policy corpus extends the exercise to realistic customer-service documents.

## Highlights

- Context-aware claim extraction that retains the original answer excerpts.
- Four verdicts: supported, contradicted, unsupported and needs review.
- Document-scoped hybrid retrieval with source provenance.
- Structured Groq verification and a credential-free local ONNX alternative.
- Separate evaluation of claim extraction, verification and evidence attribution.

## Quick start

Requires Python 3.14+ and [uv](https://docs.astral.sh/uv/). From the repository root:

```bash
uv run --package claimlens claimlens --examples --offline
```

No API key or IKEA index is required. The first run downloads local model resources. To run the regression suite:

```bash
uv run --all-packages pytest
```

For a custom reference and answer:

```bash
uv run --package claimlens claimlens --reference policy.txt --answer "Return shipping is free." --offline
```

See [setup](docs/SETUP.md) for the Python API, hosted verification and indexed policy workflow.

## Example

**Reference:** Returns are accepted within 30 days. Return shipping costs $10.

**AI answer:** Returns are accepted within 30 days. Return shipping is free. Refunds arrive in 48 hours.

| Claim | Verdict | Relevant evidence |
| --- | --- | --- |
| Returns are accepted within 30 days. | Supported | Returns are accepted within 30 days. |
| Return shipping is free. | Contradicted | Return shipping costs $10. |
| Refunds arrive in 48 hours. | Unsupported | No supporting or contradicting statement found. |

Groundedness: **1/3 (33.33%)**. This is the recorded mixed example, with the evidence shortened for display. The actual CLI returns structured JSON with verdicts, reasons, evidence and timing.

## How it works

```mermaid
flowchart LR
    A["AI answer + optional question"] --> B["Claim extraction"]
    B --> C["Evidence selection"]
    R["Reference text"] --> C
    D[("Indexed policy documents")] --> C
    C --> E["Semantic verification"]
    E --> F["Verdicts + source evidence"]
    F --> G["Groundedness report"]
```

Raw reference text is checked directly. Indexed references use semantic and lexical search restricted to the selected document. The question helps resolve context but is not evidence. Groq handles extraction and verification when configured; offline mode uses sentence extraction and a quantized NLI model.

## Evaluation

Recorded runs on 13 IKEA answers with 23 reviewed claims, alongside three standalone assessment cases:

| Metric | Groq | MiniLM INT8 (local) |
| --- | ---: | ---: |
| Assessment claims correct | 5/5 | 5/5 |
| IKEA reviewed claims correct | 23/23 | 19/23 |
| IKEA exact extraction F1 | 0.667 | 0.636 |
| IKEA citation hit rate | 18/18 | 14/18 |
| IKEA mean checker latency | 2.98 s | 54 ms |

The **23/23 result measures verification of reviewed claims, not end-to-end correctness**. The extractor merged two restrictions and lost a condition in another answer. Both errors were hidden by the aggregate groundedness score. The local fallback is faster but less reliable on the reviewed set.

The saved regression report records 24 passing tests. See [evaluation](docs/EVALUATION.md) for methodology, model comparisons, failure cases and reproduction commands.

## Stack

[Python](https://www.python.org/) · [uv](https://docs.astral.sh/uv/) · [Pydantic](https://docs.pydantic.dev/) · [LanceDB](https://lancedb.com/) · [FastEmbed](https://github.com/qdrant/fastembed) · [ONNX Runtime](https://onnxruntime.ai/) · [Groq](https://groq.com/) · [DeepEval](https://github.com/confident-ai/deepeval) · [Playwright](https://playwright.dev/python/)

## Documentation

| Document | Purpose |
| --- | --- |
| [Assessment brief](docs/brief.md) | Original requirements |
| [Setup](docs/SETUP.md) | Run the checker and configure optional services |
| [Dataset](docs/DATASET.md) | Acquisition, integrity and indexing |
| [Evaluation](docs/EVALUATION.md) | Results, experiments and limitations |
| [Technical decisions](docs/TECHNICAL_DECISIONS.md) | Design rationale and trade-offs |
| [Sources](docs/SOURCES.md) | Reference provenance and dependencies |
| [Documentation index](docs/README.md) | Further reading |

## Repository layout

```text
src/claimlens/  # Checker, claim extraction, retrieval and verification
dataset/        # Policy acquisition, conversion and indexing
evals/          # Reviewed cases, metrics and optional judge
cl_utils/       # Shared configuration and logging
tests/          # Checker regression tests
scripts/        # Environment setup
docs/           # Reproducibility and design documentation
```

## Limitations and next steps

The checker establishes support relative to a reference, not whether the reference is true or current. Missing evidence can result from retrieval or extraction failures. The reviewed dataset is small and informed development; it is not an independent production benchmark. Required facts omitted from the answer are not assessed.

The next change would be to strengthen claim decomposition and test independently verifiable restrictions and conditional claims on unseen examples before increasing model or retrieval complexity.

## AI-assisted development

The implementation was developed with Codex and checked through handwritten examples, component probes, paired comparisons, reviewed claim labels and regression tests. Unsuccessful experiments are retained in the validation reports rather than treated as successful runs. Acquired policy snapshots and raw logs remain local; do not commit credentials or send sensitive references to a hosted verifier.
