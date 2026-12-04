from dataclasses import replace

import pytest
from pytest_mock import MockerFixture

from evalscore.domain.model.evaluations.evaluation import TargetConfiguration, TargetKind
from evalscore.infrastructure.adapters.output.providers.aillm_runtime import (
    target_invoker_adapter as aillm_adapter,
)
from evalscore.infrastructure.adapters.output.providers.http.target_invoker_adapter import (
    HttpTargetInvokerAdapter,
)
from evalscore.infrastructure.adapters.output.providers.litellm.target_invoker_adapter import (
    LiteLLMTargetInvokerAdapter,
)
from evalscore.infrastructure.adapters.output.providers.target_invoker_resolver_adapter import (
    ProviderTargetInvokerResolverAdapter,
)
from tests.mothers.evaluations import an_evaluation


class TestProviderTargetInvokerResolverAdapter:
    @pytest.mark.parametrize(
        "kind",
        [TargetKind.LITELLM, TargetKind.HTTP, TargetKind.AILLM_RUNTIME],
        ids=["litellm", "http", "aillm-runtime"],
    )
    def test_when_target_kind_is_resolved_expect_matching_adapter(
        self, mocker: MockerFixture, kind: TargetKind
    ) -> None:
        adapters = {
            TargetKind.LITELLM: mocker.Mock(spec=LiteLLMTargetInvokerAdapter),
            TargetKind.HTTP: mocker.Mock(spec=HttpTargetInvokerAdapter),
            TargetKind.AILLM_RUNTIME: mocker.Mock(
                spec=aillm_adapter.AillmRuntimeTargetInvokerAdapter
            ),
        }
        resolver = ProviderTargetInvokerResolverAdapter(
            adapters[TargetKind.LITELLM],
            adapters[TargetKind.HTTP],
            adapters[TargetKind.AILLM_RUNTIME],
        )
        evaluation = replace(
            an_evaluation(),
            target=TargetConfiguration(
                kind=kind,
                profile="runtime",
                model=None if kind is TargetKind.HTTP else "openai/gpt-4.1-mini",
            ),
        )

        invoker = resolver.resolve(evaluation)

        assert invoker is adapters[kind]
