# Sources and provenance

## Reference material

The [assessment brief](brief.md) defines the task. The three [handwritten cases](../evals/datasets/cases.json) use synthetic policy text and require no external reference.

The indexed evaluation uses [IKEA US customer-service pages](https://www.ikea.com/us/en/customer-service/), including returns, delivery, payments, services and FAQs. The [reviewed cases](../evals/datasets/ikea_cases.json) pin the source document IDs and content hashes. Acquisition retains requested and final URLs, timestamps, raw HTML hashes, canonical document IDs and Markdown hashes.

The evaluated snapshot was collected in December 2026. It is not a statement of current IKEA policy, an exhaustive corpus or an IKEA-endorsed product. Raw snapshots and converted documents are local and git-ignored; acquisition permission does not establish redistribution rights.

## Tools and model references

| Component | Reference |
| --- | --- |
| Discovery | [Firecrawl](https://docs.firecrawl.dev/) |
| Rendering | [Playwright](https://playwright.dev/python/) |
| HTML extraction and conversion | [Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/bs4/doc/), [Markdownify](https://github.com/matthewwithanm/python-markdownify) |
| Chunking | [LlamaIndex](https://docs.llamaindex.ai/) |
| Embeddings | [BGE-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5), [FastEmbed](https://github.com/qdrant/fastembed) |
| Search | [LanceDB](https://lancedb.com/) |
| Local inference | [MiniLM NLI](https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768), [DeBERTa NLI](https://huggingface.co/cross-encoder/nli-deberta-v3-base), [ONNX Runtime](https://onnxruntime.ai/) |
| Hosted inference | [Groq](https://console.groq.com/docs/), [GPT-OSS](https://github.com/openai/gpt-oss) |
| Evaluation | [DeepEval](https://github.com/confident-ai/deepeval), [scikit-learn](https://scikit-learn.org/) |

Dependency versions are recorded in the workspace lockfile. Evaluation figures are from saved local JSON and regression records, not external benchmarks.
