"""Provider routing policy adapted from Vivi: model first, key second."""

from dataclasses import dataclass
from threading import Lock

from openai import APIConnectionError, APIStatusError
from pydantic import ValidationError

from claimlens.settings import GroqConfig


@dataclass(frozen=True)
class Route:
    model: str
    key_index: int

    @property
    def label(self) -> str:
        return f"groq-key-{self.key_index + 1}/{self.model}"


class RoutePool:
    def __init__(self, config: GroqConfig):
        self.routes = [
            Route(model, index)
            for model in dict.fromkeys([config.primary_model, *config.fallback_models])
            for index in range(len(config.api_keys))
        ]
        self.index = 0
        self.lock = Lock()

    def candidates(self) -> list[Route]:
        """Try every route at most once, starting with the last successful one."""
        with self.lock:
            start = self.index
        return self.routes[start:] + self.routes[:start]

    def remember(self, route: Route) -> None:
        with self.lock:
            self.index = self.routes.index(route)


def is_retryable(error: Exception) -> bool:
    if isinstance(error, APIStatusError):
        return (
            error.status_code in {408, 409, 429, 500, 502, 503, 504, 404}
            or (
                error.status_code == 400
                and any(code in str(error) for code in ("model_decommissioned", "json_validate_failed"))
            )
        )
    return isinstance(error, (APIConnectionError, ValidationError, ValueError))
