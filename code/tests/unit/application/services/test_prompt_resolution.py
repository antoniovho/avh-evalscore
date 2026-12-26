from dataclasses import replace

import pytest

from evalscore.application.services.prompts import RemotePrompt
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCaseDetails
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.prompts.prompt_reference import PromptRef, PromptSource
from evalscore.domain.model.prompts.prompt_template import messages_sha256, text_sha256
from tests.mothers.application import FIXED_TIME, _an_evaluation, _an_evaluation_case
from tests.mothers.prompts import (
    PROMPT_ID,
    SUPPORT_MESSAGES,
    InMemoryPromptRepository,
    StubRemotePromptRegistry,
    a_prompt_resolver,
    a_stored_prompt,
)

CASE_VARIABLES = {"customerName": "Ana", "topic": "billing"}


class TestPromptResolver:
    async def test_when_target_has_no_prompt_expect_independent_copy_without_snapshot(
        self,
    ) -> None:
        evaluation = _an_evaluation(repetitions=1)

        pinned = await a_prompt_resolver().pin(evaluation, ())
        evaluation.name = "Changed after pinning"

        assert pinned.prompt_snapshot is None
        assert pinned.evaluation.name == "Customer support response quality"

    async def test_when_local_prompt_has_no_version_expect_latest_pinned(self) -> None:
        repository = InMemoryPromptRepository()
        await a_stored_prompt(repository, versions=2)
        evaluation = _an_evaluation_with(PromptRef(PromptSource.LOCAL, str(PROMPT_ID)))

        pinned = await a_prompt_resolver(repository).pin(evaluation, ())

        assert pinned.evaluation.target.prompt == PromptRef(
            PromptSource.LOCAL, str(PROMPT_ID), version=2
        )
        assert evaluation.target.prompt.version is None
        assert pinned.prompt_snapshot.version == 2
        assert pinned.prompt_snapshot.name == "support-agent"
        assert pinned.prompt_snapshot.resolved_at == FIXED_TIME

    async def test_when_local_version_is_pinned_expect_that_version_snapshot(self) -> None:
        repository = InMemoryPromptRepository()
        await a_stored_prompt(repository, versions=2)
        evaluation = _an_evaluation_with(PromptRef(PromptSource.LOCAL, str(PROMPT_ID), version=1))

        pinned = await a_prompt_resolver(repository).pin(
            evaluation, (_a_case_with(CASE_VARIABLES),)
        )

        assert pinned.prompt_snapshot.messages == SUPPORT_MESSAGES
        assert pinned.prompt_snapshot.variables == ("customerName", "topic")
        assert pinned.prompt_snapshot.content_sha256 == messages_sha256(SUPPORT_MESSAGES)

    @pytest.mark.parametrize(
        ("versions", "version", "message"),
        [(0, None, "does not exist"), (1, 3, "has no version 3")],
        ids=["missing-prompt", "missing-version"],
    )
    async def test_when_local_prompt_cannot_be_resolved_expect_validation_error(
        self, versions, version, message
    ) -> None:
        repository = InMemoryPromptRepository()
        if versions:
            await a_stored_prompt(repository, versions=versions)
        evaluation = _an_evaluation_with(
            PromptRef(PromptSource.LOCAL, str(PROMPT_ID), version=version)
        )

        with pytest.raises(ValidationError, match=message):
            await a_prompt_resolver(repository).pin(evaluation, ())

    async def test_when_case_lacks_local_variables_expect_validation_error(self) -> None:
        repository = InMemoryPromptRepository()
        await a_stored_prompt(repository)
        evaluation = _an_evaluation_with(PromptRef(PromptSource.LOCAL, str(PROMPT_ID)))

        with pytest.raises(ValidationError, match="does not define the prompt variables: topic"):
            await a_prompt_resolver(repository).pin(
                evaluation, (_a_case_with({"customerName": "Ana"}),)
            )

    async def test_when_litellm_version_is_set_expect_suffix_requested_and_template_hashed(
        self,
    ) -> None:
        template = "System: help {{customerName}}."
        registry = StubRemotePromptRegistry(
            {"support-agent.v2": RemotePrompt("openai", "support-agent.v2", 2, template=template)}
        )
        evaluation = _an_evaluation_with(PromptRef(PromptSource.LITELLM, "support-agent", 2))

        pinned = await a_prompt_resolver(registry=registry).pin(evaluation, (_a_case_with({}),))

        assert registry.requested == ["support-agent.v2"]
        assert pinned.prompt_snapshot.prompt_id == "support-agent"
        assert pinned.prompt_snapshot.variables == ("customerName",)
        assert pinned.prompt_snapshot.content_sha256 == text_sha256(template)

    async def test_when_litellm_prompt_has_no_template_expect_snapshot_without_hash(
        self,
    ) -> None:
        registry = StubRemotePromptRegistry(
            {"support-agent": RemotePrompt("openai", "support-agent", 4)}
        )
        evaluation = _an_evaluation_with(PromptRef(PromptSource.LITELLM, "support-agent"))

        pinned = await a_prompt_resolver(registry=registry).pin(evaluation, ())

        assert pinned.evaluation.target.prompt.version == 4
        assert pinned.prompt_snapshot.template is None
        assert pinned.prompt_snapshot.content_sha256 is None

    async def test_when_litellm_prompt_is_missing_expect_validation_error(self) -> None:
        evaluation = _an_evaluation_with(PromptRef(PromptSource.LITELLM, "support-agent"))

        with pytest.raises(ValidationError, match="'support-agent' was not found for profile"):
            await a_prompt_resolver().pin(evaluation, ())


def _an_evaluation_with(reference: PromptRef):
    evaluation = _an_evaluation(repetitions=1)
    evaluation.target = replace(evaluation.target, prompt=reference)
    return evaluation


def _a_case_with(variables: dict[str, object]):
    return replace(_an_evaluation_case(), details=EvaluationCaseDetails(variables=variables))
