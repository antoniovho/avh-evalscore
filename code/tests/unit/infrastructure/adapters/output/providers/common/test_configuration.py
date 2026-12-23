import pytest

from evalscore.infrastructure.adapters.output.providers.common.configuration import (
    _litellm_route,
)


class TestLiteLLMRoute:
    @pytest.mark.parametrize(
        ("model", "api_base", "expected"),
        [
            ("openai/gpt-4.1-mini", None, "openai/gpt-4.1-mini"),
            ("local-model", "http://litellm:4000", "litellm_proxy/local-model"),
            ("openai/gpt-4.1-mini", "http://litellm:4000", "litellm_proxy/openai/gpt-4.1-mini"),
            ("litellm_proxy/local-model", "http://litellm:4000", "litellm_proxy/local-model"),
        ],
        ids=["direct-provider", "gateway-name", "gateway-prefixed-name", "already-proxied"],
    )
    def test_when_route_is_resolved_expect_gateway_names_sent_unchanged(
        self, model: str, api_base: str | None, expected: str
    ) -> None:
        route = _litellm_route(model, api_base)

        assert route == expected
