import pytest

from evalscore.domain.model.experiments.experiment import ArenaMatch, ArenaStatus
from evalscore.infrastructure.adapters.output.experiments.persistence.mappers import (
    experiment_persistence_mapper as mapper,
)
from evalscore.infrastructure.adapters.output.experiments.persistence.mappers.experiment_persistence_mapper import (  # noqa: E501
    _match_from_payload,
    _match_to_payload,
)
from tests.mothers.experiments import CASE_A, an_experiment


def test_experiment_mapping_preserves_definition_and_variants() -> None:
    experiment = an_experiment(
        arena_criteria="Prefer concise",
        arena_status=ArenaStatus.COMPLETED,
        arena_matches=(ArenaMatch(CASE_A, ("base", "fast"), "fast"),),
    )

    record = mapper.experiment_to_record(experiment)
    variants = mapper.variants_to_records(experiment)

    assert record.id == experiment.identifier
    assert record.arena_matches == [
        {"case_id": str(CASE_A), "contestants": ["base", "fast"], "winner": "fast"}
    ]
    assert [variant.name for variant in variants] == ["base", "fast"]
    assert variants[0].position == 0


def test_match_payload_round_trip() -> None:
    match = ArenaMatch(CASE_A, ("base", "fast"), "base")
    assert _match_from_payload(_match_to_payload(match)) == match


def test_match_payload_rejects_non_list_contestants() -> None:
    with pytest.raises(TypeError, match="contestants must be a list"):
        _match_from_payload({"case_id": str(CASE_A), "contestants": "base", "winner": "base"})
