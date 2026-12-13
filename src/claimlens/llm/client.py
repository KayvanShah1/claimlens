"""OpenAI-compatible Groq client shared by the checker and evaluation adapter."""

import json
from threading import Lock
from time import perf_counter
from typing import overload

from cl_utils import get_logger
from openai import APIConnectionError, APIStatusError, OpenAI
from pydantic import BaseModel, ValidationError

from claimlens.llm.routing import Route, RoutePool, is_retryable
from claimlens.settings import GroqConfig

logger = get_logger("claimlens.groq")


class GroqClient:
    def __init__(self, config: GroqConfig):
        if not config.api_keys:
            raise ValueError("Configure GROQ__API_KEYS for Groq extraction or judging")
        self.config = config
        self.pool = RoutePool(config)
        self.clients = [
            OpenAI(
                api_key=key.get_secret_value(),
                base_url=config.base_url,
                timeout=config.timeout_seconds,
                max_retries=0,
            )
            for key in config.api_keys
        ]
        self.lock = Lock()
        self.input_tokens = 0
        self.output_tokens = 0
        self.calls = 0

    def _response_format(self, route: Route, schema: type[BaseModel]) -> dict:
        if route.model in self.config.strict_schema_models and schema.model_config.get("extra") == "forbid":
            return {
                "type": "json_schema",
                "json_schema": {"name": schema.__name__, "strict": True, "schema": schema.model_json_schema()},
            }
        return {"type": "json_object"}

    def _request(self, route: Route, prompt: str, schema: type[BaseModel] | None):
        kwargs = {}
        if schema is not None:
            prompt += "\nReturn only JSON matching this schema:\n" + json.dumps(schema.model_json_schema())
            kwargs["response_format"] = self._response_format(route, schema)

        response = self.clients[route.key_index].chat.completions.create(
            model=route.model,
            messages=[{"role": "user", "content": prompt}],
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
        return schema.model_validate_json(content) if schema is not None else content

    @overload
    def generate[OutputT: BaseModel](self, prompt: str, schema: type[OutputT]) -> OutputT: ...

    @overload
    def generate(self, prompt: str, schema: None = None) -> str: ...

    def generate(self, prompt: str, schema: type[BaseModel] | None = None):
        routes = self.pool.candidates()
        for index, route in enumerate(routes):
            started = perf_counter()
            try:
                result = self._request(route, prompt, schema)
            except (APIConnectionError, APIStatusError, ValidationError, ValueError) as error:
                if not is_retryable(error) or index == len(routes) - 1:
                    raise RuntimeError(f"Groq request failed on {route.model} ({type(error).__name__})") from None
                logger.warning(
                    "model_fallback_activated",
                    extra={"previous_route": route.label, "next_route": routes[index + 1].label},
                )
                continue

            self.pool.remember(route)
            logger.info(
                "groq_request_completed",
                extra={"route": route.label, "duration_ms": round((perf_counter() - started) * 1000)},
            )
            return result
        raise RuntimeError("No Groq route available")

    def close(self) -> None:
        for client in self.clients:
            client.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
