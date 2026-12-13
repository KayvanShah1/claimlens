from pydantic import SecretStr

from claimlens.llm.routing import Route, RoutePool
from claimlens.settings import GroqConfig


def test_pool_starts_from_last_successful_route():
    pool = RoutePool(
        GroqConfig(
            api_keys=[SecretStr("one"), SecretStr("two")],
            primary_model="primary",
            fallback_models=["fallback"],
        )
    )
    routes = [Route("primary", 0), Route("primary", 1), Route("fallback", 0), Route("fallback", 1)]
    assert pool.candidates() == routes
    pool.remember(routes[2])
    assert pool.candidates() == routes[2:] + routes[:2]
