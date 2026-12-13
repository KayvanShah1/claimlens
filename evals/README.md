# Evaluation package

The evaluator measures reviewed-claim verification separately from end-to-end answer checking.

| Dataset | Cases | Reviewed claims |
| --- | ---: | ---: |
| [Handwritten assessment](datasets/cases.json) | 3 | 5 |
| [Indexed IKEA policies](datasets/ikea_cases.json) | 13 | 23 |

Each case has a name, answer, optional question, either inline reference text or a document ID (with a pinned hash for the IKEA cases), and reviewed claims with text, original answer excerpt, expected verdict and optional reference evidence.

From the repository root:

```bash
uv run --package evals claimlens-eval --offline
uv run --package evals claimlens-eval --cases evals/datasets/ikea_cases.json --offline
```

For hosted checking, configure Groq and omit `--offline`. For optional G-Eval judging:

```bash
uv sync --all-packages --all-extras
uv run --package evals claimlens-eval --judge
```

Judging requires Groq even if checking is offline. The indexed dataset requires the matching local reference snapshot and index. Output is JSON with aggregate metrics and case-level results; redirect stdout to a local file to retain a run.

See [evaluation methodology and results](../docs/EVALUATION.md) and [setup](../docs/SETUP.md).
