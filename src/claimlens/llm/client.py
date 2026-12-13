"""Shared Groq transport for extraction and judging; no agent runtime."""

import json
from threading import Lock
from time import perf_counter

from cl_utils import get_logger
from openai import APIConnectionError, APIStatusError, OpenAI
from pydantic import BaseModel, ValidationError

from claimlens.settings import GroqConfig

logger = get_logger("claimlens.groq")


class GroqClient:
    """Vivi's model-first, key-second sticky fallback pool with a bounded retry budget."""

    def __init__(self, config: GroqConfig):
        if not config.api_keys:
            raise ValueError("Configure GROQ__API_KEYS for Groq extraction or judging")
        self.config = config
        self.clients = [
            OpenAI(
                api_key=key.get_secret_value(),
                base_url=config.base_url,
                timeout=config.timeout_seconds,
                max_retries=0,
            )
            for key in config.api_keys
        ]
        self.routes = [
            (model, index)
            for model in dict.fromkeys([config.primary_model, *config.fallback_models])
            for index in range(len(self.clients))
        ]
        self.index = 0
        self.lock = Lock()
        self.input_tokens = 0
        self.output_tokens = 0
        self.calls = 0

    def generate(self, prompt: str, schema: type[BaseModel] | None = None):
        with self.lock:
            start = self.index
        for offset in range(len(self.routes)):
            index = (start + offset) % len(self.routes)
            model, key_index = self.routes[index]
            kwargs = {}
            request_prompt = prompt
            if schema is not None:
                json_schema = schema.model_json_schema()
                request_prompt += "\nReturn only JSON matching this schema:\n" + json.dumps(json_schema)
                if model in self.config.strict_schema_models and schema.model_config.get("extra") == "forbid":
                    kwargs["response_format"] = {
                        "type": "json_schema",
                        "json_schema": {"name": schema.__name__, "strict": True, "schema": json_schema},
                    }
                else:
                    kwargs["response_format"] = {"type": "json_object"}
            started = perf_counter()
            try:
                response = self.clients[key_index].chat.completions.create(
                    model=model,
                    messages=[{"role": "user", "content": request_prompt}],
                    temperature=self.config.temperature,
                    **kwargs,
                )
                with self.lock:
                    self.calls += 1
                    if response.usage:
                        self.input_tokens += response.usage.prompt_tokens
                        self.output_tokens += response.usage.completion_tokens
                choice = response.choices[0]
                content = choice.message.content
                if not content or choice.finish_reason == "length":
                    raise ValueError("Incomplete model output")
                result = schema.model_validate_json(content) if schema else content
            except (APIConnectionError, APIStatusError, ValidationError, ValueError) as exc:
                # As in Vivi, move to the next route only for recoverable failures.
                retryable = not isinstance(exc, APIStatusError) or (
                    exc.status_code in {408, 409, 429, 500, 502, 503, 504}
                    or exc.status_code == 404
                    or (
                        exc.status_code == 400
                        and any(code in str(exc) for code in ("model_decommissioned", "json_validate_failed"))
                    )
                )
                if not retryable or offset == len(self.routes) - 1:
                    raise RuntimeError(f"Groq request failed on {model} ({type(exc).__name__})") from None
                next_model, next_key = self.routes[(index + 1) % len(self.routes)]
                logger.warning(
                    "model_fallback_activated",
                    extra={
                        "previous_route": f"groq-key-{key_index + 1}/{model}",
                        "next_route": f"groq-key-{next_key + 1}/{next_model}",
                    },
                )
                continue
            with self.lock:
                self.index = index
            logger.info(
                "groq_request_completed",
                extra={
                    "model": model,
                    "key_number": key_index + 1,
                    "duration_ms": round((perf_counter() - started) * 1000),
                },
            )
            return result
        raise RuntimeError("No Groq route available")

    def close(self):
        for client in self.clients:
            client.close()
