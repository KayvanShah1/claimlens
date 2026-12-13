from types import SimpleNamespace

import httpx
from openai import APIConnectionError, AuthenticationError
from pydantic import SecretStr

from claimlens.llm.client import GroqClient
from claimlens.settings import GroqConfig
from claimlens.verification.models import ExtractionOutput


def test_vivi_style_route_rotation(monkeypatch):
    calls = []

    class FakeOpenAI:
        def __init__(self, api_key, **kwargs):
            self.key = api_key
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        def create(self, model, **kwargs):
            calls.append((model, self.key))
            if len(calls) == 1:
                response = httpx.Response(401, request=httpx.Request("POST", "https://example.invalid"))
                raise AuthenticationError("Invalid key", response=response, body=None)
            if len(calls) == 2:
                raise APIConnectionError(request=httpx.Request("POST", "https://example.invalid"))
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content='{"claims":[]}'), finish_reason="stop")],
                usage=None,
            )

        def close(self):
            pass

    monkeypatch.setattr("claimlens.llm.client.OpenAI", FakeOpenAI)
    client = GroqClient(GroqConfig(api_keys=[SecretStr("first"), SecretStr("second")]))
    assert client.generate("Extract claims", ExtractionOutput).claims == []
    assert client.generate("Extract claims", ExtractionOutput).claims == []
    assert calls == [
        ("openai/gpt-oss-120b", "first"),
        ("openai/gpt-oss-120b", "second"),
        ("openai/gpt-oss-20b", "first"),
        ("openai/gpt-oss-20b", "first"),
    ]
