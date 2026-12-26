import pytest
from avh_evalscore_server.models.create_prompt_request import CreatePromptRequest
from avh_evalscore_server.models.create_prompt_version_request import CreatePromptVersionRequest
from avh_evalscore_server.models.update_prompt_request import UpdatePromptRequest

from evalscore.application.ports.input.prompts.create_prompt_port import CreatePromptPort
from evalscore.application.ports.input.prompts.create_prompt_version_port import (
    CreatePromptVersionPort,
)
from evalscore.application.ports.input.prompts.get_prompt_port import GetPromptPort
from evalscore.application.ports.input.prompts.get_prompt_version_port import (
    GetPromptVersionPort,
)
from evalscore.application.ports.input.prompts.list_prompt_versions_port import (
    ListPromptVersionsPort,
)
from evalscore.application.ports.input.prompts.list_prompts_port import ListPromptsPort
from evalscore.application.ports.input.prompts.update_prompt_port import UpdatePromptPort
from evalscore.application.queries.pagination import SortOrder
from evalscore.application.queries.prompts import PromptPage, PromptSortBy, PromptVersionPage
from evalscore.domain.model.prompts.prompt import PromptVersionOrigin
from evalscore.infrastructure.adapters.input.rest.prompts import prompts_controller
from tests.mothers.application import FIXED_TIME
from tests.mothers.prompts import PROMPT_ID, SUPPORT_MESSAGES, InMemoryPromptRepository
from tests.mothers.prompts import a_stored_prompt as _a_stored_prompt

MESSAGES = [{"role": "system", "content": "You help {{customerName}} with {{topic}}."}]


@pytest.fixture
async def stored():
    prompt, versions = await _a_stored_prompt(InMemoryPromptRepository())
    return prompt, versions[0]


class TestPromptsController:
    @pytest.fixture
    def ports(self, monkeypatch, mocker, stored) -> dict[object, object]:
        prompt, version = stored
        ports = {
            CreatePromptPort: mocker.Mock(execute=mocker.AsyncMock(return_value=prompt)),
            GetPromptPort: mocker.Mock(execute=mocker.AsyncMock(return_value=prompt)),
            ListPromptsPort: mocker.Mock(
                execute=mocker.AsyncMock(return_value=PromptPage((prompt,), 0, 20, 1))
            ),
            UpdatePromptPort: mocker.Mock(execute=mocker.AsyncMock(return_value=prompt)),
            CreatePromptVersionPort: mocker.Mock(execute=mocker.AsyncMock(return_value=version)),
            GetPromptVersionPort: mocker.Mock(execute=mocker.AsyncMock(return_value=version)),
            ListPromptVersionsPort: mocker.Mock(
                execute=mocker.AsyncMock(return_value=PromptVersionPage((version,), 5, 10, 6))
            ),
        }
        monkeypatch.setattr(
            prompts_controller,
            "get_injector",
            lambda: mocker.Mock(inject=lambda port: ports[port]),
        )
        monkeypatch.setattr(prompts_controller, "current_subject", lambda: "ana@example.com")
        return ports

    async def test_when_prompt_is_created_expect_author_from_caller_and_api_prompt(
        self, ports
    ) -> None:
        request = CreatePromptRequest.from_dict(
            {"name": "support-agent", "messages": MESSAGES, "origin": "OPTIMIZER"}
        )

        response = await prompts_controller.PromptsController().create_prompt(request)

        command = ports[CreatePromptPort].execute.await_args.args[0]
        assert command.author == "ana@example.com"
        assert command.origin is PromptVersionOrigin.OPTIMIZER
        assert command.messages == SUPPORT_MESSAGES
        assert response.to_dict() == {
            "id": PROMPT_ID,
            "name": "support-agent",
            "description": None,
            "latestVersion": 1,
            "createdAt": FIXED_TIME,
            "updatedAt": FIXED_TIME,
        }

    async def test_when_prompt_is_partially_updated_expect_missing_fields_kept(self, ports) -> None:
        request = UpdatePromptRequest(description="Billing")

        await prompts_controller.PromptsController().update_prompt(PROMPT_ID, request)

        command = ports[UpdatePromptPort].execute.await_args.args[1]
        assert (command.name, command.description) == ("support-agent", "Billing")

    async def test_when_prompt_name_is_null_expect_invalid_request(self, ports) -> None:
        request = UpdatePromptRequest(name=None)

        with pytest.raises(Exception, match="name cannot be null"):
            await prompts_controller.PromptsController().update_prompt(PROMPT_ID, request)

        ports[UpdatePromptPort].execute.assert_not_awaited()

    async def test_when_prompts_are_listed_expect_query_defaults_and_page(self, ports) -> None:
        response = await prompts_controller.PromptsController().list_prompts(
            None, None, None, None, "support"
        )

        query = ports[ListPromptsPort].execute.await_args.args[0]
        assert (query.offset, query.limit, query.sort_by, query.order, query.name) == (
            0,
            20,
            PromptSortBy.UPDATED_AT,
            SortOrder.DESC,
            "support",
        )
        assert response.pagination.total == 1

    async def test_when_version_is_created_expect_api_version_with_hash(self, ports) -> None:
        request = CreatePromptVersionRequest.from_dict({"messages": MESSAGES, "notes": "n"})

        response = await prompts_controller.PromptsController().create_prompt_version(
            PROMPT_ID, request
        )

        command = ports[CreatePromptVersionPort].execute.await_args.args[1]
        assert (command.author, command.origin, command.notes) == (
            "ana@example.com",
            PromptVersionOrigin.MANUAL,
            "n",
        )
        payload = response.to_dict()
        assert payload["variables"] == ["customerName", "topic"]
        assert payload["messages"] == MESSAGES
        assert len(payload["contentSha256"]) == 64

    async def test_when_versions_are_listed_expect_paged_versions(self, ports) -> None:
        response = await prompts_controller.PromptsController().list_prompt_versions(
            PROMPT_ID, 5, 10, "ASC"
        )

        query = ports[ListPromptVersionsPort].execute.await_args.args[0]
        assert (query.prompt_id, query.offset, query.limit, query.order) == (
            PROMPT_ID,
            5,
            10,
            SortOrder.ASC,
        )
        assert (response.pagination.total, response.data[0].version) == (6, 1)

    async def test_when_version_is_read_expect_port_called_with_number(self, ports, stored) -> None:
        response = await prompts_controller.PromptsController().get_prompt_version(PROMPT_ID, 1)

        ports[GetPromptVersionPort].execute.assert_awaited_once_with(PROMPT_ID, 1)
        assert response.version == 1
