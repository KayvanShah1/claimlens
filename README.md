# ClaimLens

![ClaimLens Cover Image](/docs/assets/img/ClaimLens_cover_image.png)

Claim-level groundedness verification for AI-generated customer-support answers.

An AI assistant can give a convincing answer about a return, refund or warranty while adding a condition the policy never states. ClaimLens checks individual assertions against the supplied reference, distinguishes missing evidence from direct contradictions, and returns the evidence behind each decision.

The core checker runs on standalone reference text; an indexed IKEA US policy corpus extends it to realistic customer-service documents.

## Highlights

- Context-aware claim extraction that retains the original answer excerpts.
- Four verdicts: supported, contradicted, unsupported and needs review.
- Document-scoped hybrid retrieval with source provenance.
- Structured Groq verification and a credential-free local ONNX alternative.
- Separate evaluation of claim extraction, verification and evidence attribution.

## Quick start

### Prerequisites

- Python 3.14+
- [uv](https://docs.astral.sh/uv/)
- Internet access for initial dependency and model downloads

### Installation

```bash
git clone https://github.com/KayvanShah1/claimlens.git
cd claimlens
uv sync --all-packages
```

### Run the assessment examples

```bash
uv run claimlens --examples --offline
```

No API key, external database or IKEA policy index is required.
The local ONNX model and tokenizer are downloaded automatically on the first run.

### Hosted verification (optional)

Create a `.env` file in the repository root using `.env.example`
and configure your Groq credentials:

```dotenv
GROQ__API_KEYS=["your-api-key"]
EXTRACTION_MODE=auto
```

```bash
uv run claimlens --examples
```

### Verify a custom answer

Try the supplied synthetic [policy](examples/policy.txt) and [answer](examples/answer.txt):

```bash
uv run claimlens --reference examples/policy.txt --answer-file examples/answer.txt --offline
```

The expected verdicts are supported, contradicted, supported and unsupported (50% groundedness). Omit `--offline` for configured hosted verification. The CLI displays Rich tables by default; add `--json` for structured output.

### Run tests

```bash
uv run --all-packages pytest
```

> See [Setup](docs/SETUP.md) for the Python API, configuration,
> indexed policy verification and evaluation workflows.

## Example

**Reference:** Returns are accepted within 30 days. Return shipping costs $10.

**AI answer:** Returns are accepted within 30 days. Return shipping is free. Refunds arrive in 48 hours.

| Claim | Verdict | Relevant evidence |
| --- | --- | --- |
| Returns are accepted within 30 days. | Supported | Returns are accepted within 30 days. |
| Return shipping is free. | Contradicted | Return shipping costs $10. |
| Refunds arrive in 48 hours. | Unsupported | No supporting or contradicting statement found. |

Groundedness: **1/3 (33.33%)**. This is the recorded mixed example, with the evidence shortened for display. The CLI displays verdicts, reasons, evidence and timing; use `--json` for structured output.

## How it works

```mermaid
---
config:
  layout: elk
---
flowchart TB
    A["AI-generated answer"] --> C["Context-aware claim extraction"]
    B["Optional customer question"] --> C

    C --> D["Evidence selection"]
    C --> H["Document-scoped hybrid retrieval"]

    R["Optional Raw reference document"] --> D
    I[("Indexed policy knowledge")] --> H
    H --> D

    D --> E["Groundedness verification"]
    E --> F["Validated verdicts and source evidence"]
    F --> G["Groundedness report"]

    G -.-> V["Evaluation and quality checks"]
    GT["Reviewed claims and evidence"] -.-> V

    style V stroke-dasharray:5 5
```

Raw reference text is checked directly. Indexed references use semantic and lexical search restricted to the selected document. The question helps resolve context but is not evidence. Groq handles extraction and verification when configured; offline mode uses sentence extraction and a quantized NLI model.

## Evaluation

Recorded runs on 13 IKEA answers with 23 reviewed claims, alongside three standalone assessment cases:

| Metric | Groq | MiniLM INT8 | DeBERTa FP32 |
| --- | ---: | ---: | ---: |
| Assessment claims correct | **5/5** | **5/5** | 3/5 |
| IKEA reviewed claims correct | **23/23** | 19/23 | 18/23 |
| IKEA verification accuracy | **100%** | 82.61% | 78.26% |
| IKEA macro F1 | **1.000** | 0.813 | 0.601 |
| IKEA exact extraction F1 | **0.667** | 0.636 | 0.636 |
| IKEA citation hit rate | **18/18** | 14/18 | 13/18 |
| IKEA groundedness MAE | **0.000** | 0.167 | 0.154 |
| IKEA mean checker latency | 2,979 ms | **54 ms** | 119 ms |
| IKEA p95 checker latency | 4,633 ms | **100 ms** | 205 ms |

Groq achieved the highest verification accuracy, while `MiniLM INT8`
provided the best balance of accuracy and CPU inference latency among
the evaluated local models. `DeBERTa FP32` did not consistently improve
verification quality despite its higher inference cost.

> The **23/23 result measures verification of reviewed claims, not
end-to-end correctness**. The extractor merged two independent
restrictions and lost a condition in another answer. Both errors
were hidden by the aggregate groundedness score.

See [Evaluation](docs/EVALUATION.md) for methodology, ablation studies,
failure analysis and reproduction commands.

## Stack

[![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![uv](https://img.shields.io/badge/uv-DE5FE9?style=for-the-badge&logo=uv&logoColor=white)](https://docs.astral.sh/uv/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?style=for-the-badge&logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![LanceDB](https://img.shields.io/badge/LanceDB-FFB000?style=for-the-badge&logoColor=white)](https://lancedb.com/)
[![FastEmbed](https://img.shields.io/badge/FastEmbed-DC244C?style=for-the-badge&logoColor=white)](https://github.com/qdrant/fastembed)
[![ONNX Runtime](https://img.shields.io/badge/ONNX_Runtime-005CED?style=for-the-badge&logo=onnx&logoColor=white)](https://onnxruntime.ai/)
[![Groq](https://img.shields.io/badge/Groq-F55036?style=for-the-badge&logoColor=white)](https://groq.com/)
[![DeepEval](https://img.shields.io/badge/DeepEval-6366F1?style=for-the-badge&logoColor=white)](https://github.com/confident-ai/deepeval)
[![Playwright](https://img.shields.io/badge/Playwright-2EAD33?style=for-the-badge&logo=playwright&logoColor=white)](https://playwright.dev/python/)
[![Firecrawl](https://img.shields.io/badge/Firecrawl-FF4F00?style=for-the-badge&logoColor=white)](https://www.firecrawl.dev/)
[![LlamaIndex](https://img.shields.io/badge/LlamaIndex-713BDB?style=for-the-badge&logoColor=white)](https://www.llamaindex.ai/)
[![Hugging Face](https://img.shields.io/badge/Hugging_Face-FFD21E?style=for-the-badge&logo=huggingface&logoColor=black)](https://huggingface.co/)
[![pytest](https://img.shields.io/badge/pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)](https://docs.pytest.org/)
[![Ruff](https://img.shields.io/badge/Ruff-D7FF64?style=for-the-badge&logo=ruff&logoColor=black)](https://docs.astral.sh/ruff/)

## Documentation

| Document | Purpose |
| --- | --- |
| [Setup](docs/SETUP.md) | Run the checker and configure optional services |
| [Dataset](docs/DATASET.md) | Acquisition, integrity and indexing |
| [Evaluation](docs/EVALUATION.md) | Results, experiments and limitations |
| [Technical decisions](docs/TECHNICAL_DECISIONS.md) | Design rationale and trade-offs |
| [Sources](docs/SOURCES.md) | Reference provenance and dependencies |
| [Documentation index](docs/README.md) | Further reading |
| [GitHub Wiki](https://github.com/KayvanShah1/claimlens/wiki) | Detailed architecture, experiments and validation |

## Repository layout

```bash
claimlens/
├── src/
│   └── claimlens/    # Checker, claim extraction, retrieval and verification
├── dataset/          # Policy acquisition, conversion and indexing
├── evals/            # Reviewed cases, metrics and optional judge
├── cl_utils/         # Shared configuration and logging
├── examples/         # Standalone policy and answer
├── tests/            # Checker regression tests
├── scripts/          # Environment setup
└── docs/             # Reproducibility and design documentation
```

## Limitations and next steps

The checker establishes support relative to a reference, not whether the reference is true or current. Missing evidence can result from retrieval or extraction failures. The reviewed dataset is small and informed development; it is not an independent production benchmark. Required facts omitted from the answer are not assessed.

The next change would be to strengthen claim decomposition and test independently verifiable restrictions and conditional claims on unseen examples before increasing model or retrieval complexity.

---

### Disclaimer
<sub>ClaimLens is an experimental AI assurance project developed for a technical assessment. Its verdicts indicate groundedness relative to the supplied reference, not factual correctness or policy validity. It is not affiliated with or endorsed by IKEA or any of the technology providers mentioned. All trademarks and logos belong to their respective owners. The system is not intended for production use without further evaluation and human oversight.</sub>
