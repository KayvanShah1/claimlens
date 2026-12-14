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

### Verify a standalone answer

The [sample policy](examples/policy.txt) adapts two processed IKEA US snapshots from December 2026, [Return policy](https://www.ikea.com/us/en/customer-service/returns-claims/) (`IKEA-US-009.md`) and [Shipping and delivery terms](https://www.ikea.com/us/en/customer-service/terms-conditions/delivery-terms-and-conditions-pub7aa7b291/) (`IKEA-US-135.md`, section 4). Both modes read the bundled files directly. You can run them without the IKEA dataset or a LanceDB index.

**Customer question**

> I bought an unopened cabinet and a custom countertop for my kitchen. Can I return both, who pays for shipping, and when will I get my refund?

**[AI answer](examples/answer.txt)**

> You can return your new, unopened cabinet within 365 days with proof of purchase for a full refund. Custom countertops can also be returned. You pay for return shipping unless the product was missing pieces or damaged before delivery. Refunds are processed within 48 hours.

#### Offline with MiniLM

```bash
uv run claimlens --offline --reference examples/policy.txt --answer-file examples/answer.txt --question "I bought an unopened cabinet and a custom countertop for my kitchen. Can I return both, who pays for shipping, and when will I get my refund?"
```

#### Online with Groq

[Configure Groq](#hosted-verification-optional) first. This command sends the question, answer and reference text to Groq. Set `EXTRACTION_MODE=groq` in `.env` to require hosted inference. The default `auto` mode allows local fallback.

```bash
uv run claimlens --reference examples/policy.txt --answer-file examples/answer.txt --question "I bought an unopened cabinet and a custom countertop for my kitchen. Can I return both, who pays for shipping, and when will I get my refund?"
```

#### Expected and observed verdicts

| Claim | Expected | Offline · MiniLM | Online · Groq |
| --- | --- | --- | --- |
| New, unopened cabinet eligible for a full refund within 365 days with proof of purchase | Supported | Unsupported | Supported |
| Custom countertops can also be returned | Contradicted | Contradicted | Contradicted |
| Buyer pays return shipping unless pieces were missing or damage occurred before delivery | Supported | Supported | Supported |
| Refunds are processed within 48 hours | Unsupported | Unsupported | Unsupported |

MiniLM matched **3/4** verdicts and reported **25% groundedness**. Groq matched **4/4** and reported **50% groundedness** in this run. The policy explicitly excludes custom countertops and gives no refund processing deadline. Hosted results can vary.

### Test your own reference and answer

Save the reference as a UTF-8 text or Markdown file and the answer as a separate UTF-8 text file. Replace the quoted paths below with your own. Paths can be absolute or relative to the directory where you run the command.

```bash
# Offline
uv run claimlens --reference "my-policy.md" --answer-file "my-answer.txt" --offline

# Online with Groq configured
uv run claimlens --reference "my-policy.md" --answer-file "my-answer.txt"
```

For a short answer, use `--answer` instead of `--answer-file`. The optional `--question` supplies context. Add `--json` for machine-readable output.

```bash
uv run claimlens --reference "my-policy.md" --answer "You can return the item within 30 days." --question "How long do I have to return it?" --offline --json
```

### Verify an indexed answer

With the [IKEA US index](docs/SETUP.md#indexed-references) available, supply the ID of the reference document.

```bash
uv run claimlens --document-id IKEA-US-010 --answer "Opened products can be returned within 180 days." --offline
```

### Run tests

```bash
uv run --all-packages pytest
```

> See [Setup](docs/SETUP.md) for the Python API, configuration,
> indexed policy verification and evaluation workflows.

## How it works

```mermaid
---
config:
  layout: elk
---
flowchart TB
    A["AI-generated answer"] --> C["Context-aware claim extraction"]
    B["Optional customer question"] --> C

    R{"Required reference · choose one"}
    R -->|Raw text| D["Direct reference"]
    R -->|Document ID| H["Document-scoped hybrid retrieval"]
    I[("LanceDB")] --> H
    C --> H
    C --> S["Evidence for each claim"]
    D --> S
    H --> S
    S --> E["Groundedness verification"]
    E --> F["Validated verdicts and source evidence"]
    F --> G["Groundedness report"]

    G -.-> V["Evaluation and quality checks"]
    GT["Reviewed claims and evidence"] -.-> V

    style V stroke-dasharray:5 5
```

Raw reference text is checked directly. Indexed references use semantic and lexical search restricted to the selected document. The question helps resolve context but is not evidence. Groq handles extraction and verification when configured; offline mode uses sentence extraction and a quantized NLI model.

## Evaluation

MiniLM verified **27 of 32 reviewed claims (84.38%)** on the fixed development examples. All three assessment answers passed. No incorrect claim received a supported verdict on this set.

| Offline evaluation | Answers | Correct reviewed verdicts |
| --- | ---: | ---: |
| Original assessment | 3 | 5/5 |
| Indexed IKEA policies | 13 | 19/23 |
| [Original standalone regression](docs/EVALUATION.md#standalone-false-conflict) | 1 | 3/4 |

The IKEA-inspired standalone demo above is separate from these 32 reviewed claims.

Reviewed verification starts from manually identified claims. Starting from the original answers, the offline checker matched the full verdict sequence in **11/17** cases. Groundedness measures the fraction of claims marked supported. Its mean absolute error was **0.0637** on reviewed claims and **0.1422** after extraction.

Groq matched 5/5 assessment and 23/23 IKEA reviewed verdicts in the hosted rerun. Even with correct labels, two extracted refund claims lost the condition that the order had already shipped.

See [Evaluation](docs/EVALUATION.md) for the five missed verdicts, end-to-end results, historical comparisons and reproduction commands.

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
├── examples/         # Standalone IKEA US policy adaptation and answer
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
