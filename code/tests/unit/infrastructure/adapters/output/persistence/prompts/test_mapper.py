from dataclasses import replace

import pytest

from evalscore.domain.model.evaluations.evaluation import TargetConfiguration, TargetKind
from evalscore.domain.model.prompts.prompt_reference import PromptRef, PromptSnapshot, PromptSource
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.mappers.evaluation_run_persistence_mapper import (  # noqa: E501
    run_from_record,
    run_to_record,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.mappers.evaluation_persistence_mapper import (  # noqa: E501
    evaluation_from_payload,
    evaluation_to_payload,
)
from evalscore.infrastructure.adapters.output.prompts.persistence.mappers.prompt_persistence_mapper import (  # noqa: E501
    prompt_from_record,
    prompt_to_record,
    version_from_record,
    version_to_record,
)
from tests.mothers.application import FIXED_TIME
from tests.mothers.evaluations import a_run, an_evaluation
from tests.mothers.prompts import InMemoryPromptRepository, a_local_prompt_snapshot, a_stored_prompt


class TestPromptPersistenceMapper:
    async def test_when_prompt_and_version_are_stored_expect_round_trip(self) -> None:
        prompt, versions = await a_stored_prompt(InMemoryPromptRepository())
        version = replace(versions[0], notes="initial", author="ana")

        restored_prompt = prompt_from_record(prompt_to_record(prompt))
        restored_version = version_from_record(version_to_record(version))

        assert restored_prompt == prompt
        assert restored_version == version
        assert restored_version.content_sha256 == version.content_sha256


class TestPromptReferencePersistence:
    def test_when_target_has_prompt_expect_evaluation_payload_round_trip(self) -> None:
        target = TargetConfiguration(
            kind=TargetKind.LITELLM,
            profile="gw",
            model="m",
            prompt=PromptRef(PromptSource.LITELLM, "support-agent", 2),
        )
        evaluation = replace(an_evaluation(), target=target)

        payload = evaluation_to_payload(evaluation)

        assert payload["target"]["prompt"] == {
            "source": "LITELLM",
            "prompt_id": "support-agent",
            "version": 2,
        }
        assert evaluation_from_payload(payload) == evaluation

    @pytest.mark.parametrize(
        "snapshot",
        [
            a_local_prompt_snapshot(),
            PromptSnapshot(
                PromptSource.LITELLM,
                "support-agent",
                3,
                FIXED_TIME,
                template="Help {{customerName}}.",
                variables=("customerName",),
                content_sha256="a" * 64,
            ),
        ],
        ids=["local", "litellm"],
    )
    def test_when_run_has_prompt_snapshot_expect_record_round_trip(self, snapshot) -> None:
        run = replace(a_run(), prompt_snapshot=snapshot)

        record = run_to_record(run)

        assert record.snapshot["prompt"]["version"] == snapshot.version
        assert run_from_record(record) == run

    def test_when_run_record_predates_prompts_expect_no_snapshot(self) -> None:
        record = run_to_record(a_run())
        record.snapshot.pop("prompt", None)

        assert run_from_record(record).prompt_snapshot is None
