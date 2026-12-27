from datetime import UTC, datetime

import pytest

from evalscore.application.ports.input.catalog.get_target_profile_prompt_port import (
    GetTargetProfilePromptPort,
)
from evalscore.application.ports.input.catalog.list_judge_profile_models_port import (
    ListJudgeProfileModelsPort,
)
from evalscore.application.ports.input.catalog.list_judge_profiles_port import (
    ListJudgeProfilesPort,
)
from evalscore.application.ports.input.catalog.list_metrics_port import ListMetricsPort
from evalscore.application.ports.input.catalog.list_target_profile_models_port import (
    ListTargetProfileModelsPort,
)
from evalscore.application.ports.input.catalog.list_target_profile_prompts_port import (
    ListTargetProfilePromptsPort,
)
from evalscore.application.ports.input.catalog.list_target_profiles_port import (
    ListTargetProfilesPort,
)
from evalscore.application.services.availability import AvailabilityStatus
from evalscore.application.services.catalog import (
    JudgeProfileDescriptor,
    JudgeProvider,
    ProfileModels,
    TargetProfileDescriptor,
)
from evalscore.application.services.prompts import (
    ProfilePrompts,
    RemotePrompt,
    RemotePromptDescriptor,
)
from evalscore.domain.model.evaluations.evaluation import TargetKind
from evalscore.domain.model.evaluations.metric_catalog import METRIC_CATALOG
from evalscore.infrastructure.adapters.input.rest.catalog import catalog_controller


class TestCatalogController:
    @pytest.fixture
    def ports(self, monkeypatch, mocker) -> dict[object, object]:
        ports = {
            ListMetricsPort: mocker.Mock(execute=mocker.Mock(return_value=METRIC_CATALOG)),
            ListJudgeProfilesPort: mocker.Mock(
                execute=mocker.Mock(
                    return_value=(JudgeProfileDescriptor("local", JudgeProvider.OLLAMA),)
                )
            ),
            ListJudgeProfileModelsPort: mocker.Mock(
                execute=mocker.AsyncMock(
                    return_value=ProfileModels(
                        "openai", AvailabilityStatus.UNAVAILABLE, detail="rejected"
                    )
                )
            ),
            ListTargetProfilesPort: mocker.Mock(
                execute=mocker.Mock(
                    return_value=(TargetProfileDescriptor("agent", TargetKind.HTTP),)
                )
            ),
            ListTargetProfileModelsPort: mocker.Mock(
                execute=mocker.AsyncMock(
                    return_value=ProfileModels("gw", AvailabilityStatus.AVAILABLE, ("a", "b"))
                )
            ),
            ListTargetProfilePromptsPort: mocker.Mock(
                execute=mocker.AsyncMock(
                    return_value=ProfilePrompts(
                        "gw",
                        AvailabilityStatus.AVAILABLE,
                        (
                            RemotePromptDescriptor(
                                "support-agent",
                                version=2,
                                prompt_type="db",
                                environment="production",
                                updated_at=datetime(2026, 5, 2, tzinfo=UTC),
                            ),
                        ),
                    )
                )
            ),
            GetTargetProfilePromptPort: mocker.Mock(
                execute=mocker.AsyncMock(
                    return_value=RemotePrompt(
                        "gw",
                        "support-agent",
                        2,
                        template="Help {{customerName}}.",
                        environments=("production",),
                    )
                )
            ),
        }
        injector = mocker.Mock(inject=lambda port: ports[port])
        monkeypatch.setattr(catalog_controller, "get_injector", lambda: injector)
        return ports

    async def test_when_metrics_are_listed_expect_contract_fields(self, ports) -> None:
        response = await catalog_controller.CatalogController().list_catalog_metrics()

        metric = response.to_dict()["data"][0]
        assert metric["kind"] == "G_EVAL"
        assert metric["family"] == "RESPONSE"
        assert metric["requiresJudge"] is True
        assert metric["parameters"][0]["name"] == "criteria"
        assert {"caseKind": "SINGLE_TURN", "requiredFields": ["input"]} in metric[
            "caseRequirements"
        ]
        assert len(response.data) == len(METRIC_CATALOG)

    async def test_when_judge_profiles_are_listed_expect_name_and_provider(self, ports) -> None:
        response = await catalog_controller.CatalogController().list_judge_profiles()

        assert response.to_dict() == {"data": [{"name": "local", "provider": "OLLAMA"}]}

    async def test_when_judge_models_are_unavailable_expect_status_and_detail(self, ports) -> None:
        response = await catalog_controller.CatalogController().list_judge_profile_models("openai")

        ports[ListJudgeProfileModelsPort].execute.assert_awaited_once_with("openai")
        assert response.to_dict() == {
            "profile": "openai",
            "status": "UNAVAILABLE",
            "detail": "rejected",
            "models": [],
        }

    @pytest.mark.parametrize(
        ("kind", "expected"), [(None, None), ("HTTP", TargetKind.HTTP)], ids=["all", "http"]
    )
    async def test_when_target_profiles_are_listed_expect_typed_kind_filter(
        self, ports, kind, expected
    ) -> None:
        response = await catalog_controller.CatalogController().list_target_profiles(kind)

        ports[ListTargetProfilesPort].execute.assert_called_once_with(expected)
        assert response.to_dict()["data"] == [
            {"name": "agent", "kind": "HTTP", "modelSelection": False}
        ]

    async def test_when_target_models_are_read_expect_kind_profile_and_model_ids(
        self, ports
    ) -> None:
        response = await catalog_controller.CatalogController().list_target_profile_models(
            "LITELLM", "gw"
        )

        ports[ListTargetProfileModelsPort].execute.assert_awaited_once_with(
            TargetKind.LITELLM, "gw"
        )
        assert response.to_dict()["models"] == [{"id": "a"}, {"id": "b"}]

    async def test_when_target_prompts_are_listed_expect_descriptors(self, ports) -> None:
        response = await catalog_controller.CatalogController().list_target_profile_prompts(
            "LITELLM", "gw"
        )

        ports[ListTargetProfilePromptsPort].execute.assert_awaited_once_with(
            TargetKind.LITELLM, "gw"
        )
        payload = response.to_dict()
        assert payload["status"] == "AVAILABLE"
        assert payload["prompts"] == [
            {
                "id": "support-agent",
                "version": 2,
                "promptType": "db",
                "environment": "production",
                "updatedAt": datetime(2026, 5, 2, tzinfo=UTC),
            }
        ]

    async def test_when_target_prompt_is_read_expect_template_and_environments(self, ports) -> None:
        response = await catalog_controller.CatalogController().get_target_profile_prompt(
            "LITELLM", "gw", "support-agent.v2"
        )

        ports[GetTargetProfilePromptPort].execute.assert_awaited_once_with(
            TargetKind.LITELLM, "gw", "support-agent.v2"
        )
        assert response.to_dict() == {
            "profile": "gw",
            "id": "support-agent",
            "version": 2,
            "promptType": None,
            "template": "Help {{customerName}}.",
            "environments": ["production"],
        }
