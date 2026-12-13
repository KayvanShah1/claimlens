# ClaimLens validation reports

13 December 2026 · Windows, CPU inference · [Implementation at dcaabca](https://github.com/KayvanShah1/claimlens/tree/dcaabca)

**Groq classified all 23 reviewed IKEA claims correctly. It extracted 22 claims from the same 13 answers.** It combined two restrictions in one answer and lost a condition in another. Both answers still received the expected groundedness score. The most useful next check is whether each extracted claim can stand alone with its original scope.

| Report | What it covers |
| --- | --- |
| [Evaluation and failures](evaluation.md) | Three assignment examples, all 13 IKEA cases, per-case verdicts, extraction quality, latency and tokens |
| [Ablations](ablations.md) | Full documents vs hybrid retrieval, MiniLM vs DeBERTa, evidence selection, Groq, eight extra probes and judge variability |
| [Component checks](components.md) | Live API checks, extraction, retrieval scores, raw ONNX outputs, verdict thresholds, citation validation and regression tests |
| [Data preparation](data-preparation.md) | Crawl and cache repairs, conversion, deduplication, indexing, measured timings and integrity checks |

## Main results

The checker used the existing IKEA index for every row. Accuracy measures verification of the same 23 manually reviewed claims. Extraction F1 compares the claims generated from the answers with those reviewed claims.

| Checker | Correct verdicts | Exact extraction F1 | Mean time per answer |
| --- | ---: | ---: | ---: |
| Groq with hybrid retrieval, judged run | 23/23 | 0.667 | 2,815 ms |
| Sentence splitting and MiniLM INT8 | 19/23 | 0.636 | 54 ms |
| Sentence splitting and DeBERTa FP32 | 18/23 | 0.636 | 119 ms |

- **Retrieval** found 17 of 18 expected excerpts at rank one and all 18 by rank two. The five unsupported claims have no reference excerpt to retrieve.
- **Model choice** reflects this sample. Groq handles decomposition and verification when configured. MiniLM is the local default. DeBERTa remains selectable.
- **Scope** covers seven IKEA documents out of 299 indexed documents. The cases informed development. These results describe the saved runs and provide no estimate of accuracy across the full corpus.

## Repeat the evaluation

From the workspace root, with the existing dependencies, cached models and IKEA index in place, these PowerShell commands leave the corpus and index intact.

```powershell
# Three handwritten cases, entirely local
uv run --no-sync claimlens-eval --offline

# Thirteen IKEA cases, entirely local
uv run --no-sync claimlens-eval --offline --cases evals/datasets/ikea_cases.json

# Groq extraction and verification, with and without G-Eval
$env:EXTRACTION_MODE = "groq"
uv run --no-sync claimlens-eval --cases evals/datasets/ikea_cases.json
uv run --no-sync claimlens-eval --cases evals/datasets/ikea_cases.json --judge
```

The last two commands require configured Groq credentials. The checker sends the question and answer for extraction and supplies claims with retrieved passages for verification. For an inline reference it supplies the reference text. Adding `--judge` makes external calls even with `--offline`. Keep credentials out of reports and terminal output.

## Evidence and scope

The tables come from the 12–13 December pipeline logs, component probes and saved evaluations. The reports identify local files by name for traceability. `logs/`, `var/validation/`, raw documents, model caches and LanceDB files are git-ignored. The [assignment cases](../../evals/datasets/cases.json) and [IKEA cases](../../evals/datasets/ikea_cases.json) are versioned. Earlier experiments used smaller sets and earlier code. Their results appear separately in the ablations.

No acquisition, conversion, embedding or index build was run to prepare these reports.
