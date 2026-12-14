# Setup and usage

## Requirements

Python 3.14+, uv and an internet connection for the initial dependency and model downloads. The standalone checker does not require Firecrawl, Groq or a policy index.

From the repository root:

```bash
uv sync --all-packages
uv run --package claimlens claimlens --examples --offline
uv run --all-packages pytest
```

The examples cover supported, unsupported and mixed answers. The CLI displays Rich tables by default; add `--json` to emit structured JSON. Diagnostics are logged separately. Use `--help` for available arguments.

## Custom references

See the [standalone walkthrough](../README.md#verify-a-standalone-answer) for the IKEA US example, both inference modes and observed verdicts. The bundled text files work without an index.

For your own inputs, pass the path to a UTF-8 document with `--reference` and either a file with `--answer-file` or inline text with `--answer`. The [custom input examples](../README.md#test-your-own-reference-and-answer) show both forms. Only send material to Groq that you have permission to share.

You can also call the checker from Python.

```python
from claimlens.settings import CheckerSettings
from claimlens.verification.checker import check_groundedness

result = check_groundedness(
    "Returns are accepted within 30 days.",
    "Returns are accepted within 30 days.",
    settings=CheckerSettings(extraction_mode="sentence"),
)
print(result.model_dump_json(indent=2))
```

## Hosted verification

Copy [.env.example](../.env.example) to `.env` and set the following values:

```dotenv
GROQ__API_KEYS=["your-key"]
EXTRACTION_MODE=auto
```

Run the same CLI without `--offline`. Auto mode uses Groq when credentials are available and can fall back to local inference after exhausted provider requests. Explicit `groq` mode surfaces provider failures. The default primary model is GPT-OSS-120B; configured fallback models and credentials are tried by the router. Never commit keys. Hosted verification transmits the answer and relevant reference text to Groq.

## Indexed references

If the manifest and LanceDB index are already present, skip acquisition. A fresh build requires `FIRECRAWL_API_KEY` in the root environment and the following commands.

```bash
uv run --package dataset playwright install chromium
uv run --package dataset ikea-pipeline
```

To query the existing index, supply a document ID instead of a reference file.

```bash
uv run --package claimlens claimlens --document-id IKEA-US-010 --answer "Opened products can be returned within 180 days." --offline
```

The ID must exist in your manifest. See the [dataset package](../dataset/README.md) for archive and index-only modes. A newly acquired corpus may differ from the evaluated snapshot; indexed evaluation checks pinned document hashes.

## Tests and evaluation

```bash
uv run --all-packages pytest
uv run --package evals claimlens-eval --offline
uv run --package evals claimlens-eval --cases evals/datasets/ikea_cases.json --offline
```

The IKEA evaluation requires the matching local corpus and index. The full PowerShell validation also installs the optional DeepEval dependency and enables real ONNX inference.

```powershell
uv sync --all-packages --all-extras
$env:CLAIMLENS_RUN_MODEL_TESTS = "1"
uv run --all-packages pytest -v
```

With the evaluated index present, expect one documented `xfail` for the [original standalone regression](EVALUATION.md#standalone-false-conflict). Without the optional extras, the DeepEval check skips. See [Evaluation](EVALUATION.md) for the results and hosted commands.

## Troubleshooting

- First run: allow dependency and model downloads; subsequent runs reuse local caches.
- Indexed references: verify the manifest, canonical Markdown and index match; rebuild after changing corpus or embedding settings.
- Windows: install full Chromium for non-headless crawling; set `$env:PYTHONIOENCODING = "utf-8"` if the terminal has encoding problems.
- Provider errors: use offline mode or inspect configured credentials and model routes. Offline mode avoids provider calls unless evaluation explicitly requests the judge.
