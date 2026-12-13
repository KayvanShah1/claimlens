"""Three-way NLI using the published quantized ONNX model, without PyTorch."""

import json
from itertools import batched

import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

from claimlens.settings import CheckerSettings
from claimlens.verification.models import Evidence, ScoredEvidence


class NLIModel:
    def __init__(self, settings: CheckerSettings):
        self.config = settings.nli

        def download(filename):
            return hf_hub_download(
                repo_id=self.config.model_name, filename=filename, cache_dir=settings.nli_cache_dir
            )

        self.tokenizer = Tokenizer.from_file(download(self.config.tokenizer_filename))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        with open(download(self.config.config_filename), encoding="utf-8") as file:
            model_config = json.load(file)
        self.labels = {str(label).lower(): int(index) for index, label in model_config["id2label"].items()}
        if set(self.labels) != {"entailment", "contradiction", "neutral"}:
            raise ValueError("Expected a three-way NLI model")
        self.pad_id = model_config["pad_token_id"]
        options = ort.SessionOptions()
        options.intra_op_num_threads = self.config.threads
        self.session = ort.InferenceSession(
            download(self.config.model_filename), sess_options=options, providers=["CPUExecutionProvider"]
        )
        self.input_names = [item.name for item in self.session.get_inputs()]

    def _windows(self, evidence: Evidence, claim: str):
        overhead = len(self.tokenizer.encode("", claim).ids)
        budget = min(self.config.window_size, self.config.max_tokens - overhead)
        if budget < 1:
            raise ValueError("Claim exceeds the NLI token budget")
        tokens = self.tokenizer.encode(evidence.text, add_special_tokens=False)
        offsets = tokens.offsets
        start = 0
        while start < len(offsets):
            end = min(start + budget, len(offsets))
            # Verify the actual pair length; never silently truncate a claim or evidence.
            while end > start:
                text = evidence.text[offsets[start][0]:offsets[end - 1][1]]
                encoding = self.tokenizer.encode(text, claim)
                if len(encoding.ids) <= self.config.max_tokens:
                    break
                end -= 1
            if end == start:
                raise ValueError("Unable to fit evidence and claim into NLI token budget")
            if text.strip():
                yield evidence.model_copy(update={"text": text}), encoding
            if end == len(offsets):
                break
            start = max(start + 1, end - self.config.window_overlap)

    def score(self, claim: str, candidates: list[Evidence]) -> list[ScoredEvidence]:
        pairs = (pair for candidate in candidates for pair in self._windows(candidate, claim))
        results = []
        for batch in batched(pairs, self.config.batch_size):
            width = max(len(encoding.ids) for _, encoding in batch)
            input_ids, attention_mask, token_type_ids = [], [], []
            for _, encoding in batch:
                padding = width - len(encoding.ids)
                input_ids.append(encoding.ids + [self.pad_id] * padding)
                attention_mask.append(encoding.attention_mask + [0] * padding)
                token_type_ids.append(encoding.type_ids + [0] * padding)
            values = {
                "input_ids": input_ids,
                "attention_mask": attention_mask,
                "token_type_ids": token_type_ids,
            }
            inputs = {name: np.asarray(values[name], dtype=np.int64) for name in self.input_names}
            logits = self.session.run(None, inputs)[0]
            exp = np.exp(logits - logits.max(axis=1, keepdims=True))
            probabilities = exp / exp.sum(axis=1, keepdims=True)
            for (evidence, _), row in zip(batch, probabilities, strict=True):
                results.append(
                    ScoredEvidence(
                        **evidence.model_dump(),
                        **{label: float(row[index]) for label, index in self.labels.items()},
                    )
                )
        return results
