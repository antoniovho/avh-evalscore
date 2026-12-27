"""Map Experiment aggregates to and from persistence DTOs."""

from collections.abc import Mapping
from uuid import UUID

from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.domain.model.experiments.experiment import (
    ArenaMatch,
    ArenaStatus,
    Experiment,
    ExperimentVariant,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.mappers.target_persistence_mapper import (  # noqa: E501
    target_from_payload,
    target_to_payload,
)
from evalscore.infrastructure.adapters.output.experiments.persistence.dtos.experiment_dto import (
    ExperimentRecord,
    ExperimentVariantRecord,
)
from evalscore.infrastructure.adapters.output.experiments.persistence.repositories.experiment_repository import (  # noqa: E501
    StoredExperiment,
)


def experiment_to_record(experiment: Experiment) -> ExperimentRecord:
    """Create the experiment row; variants are written only once, at creation."""
    return ExperimentRecord(
        id=experiment.identifier,
        evaluation_id=experiment.evaluation_id,
        name=experiment.name,
        description=experiment.description,
        baseline_variant=experiment.baseline_variant,
        repetitions=experiment.repetitions,
        arena_criteria=experiment.arena_criteria,
        arena_status=experiment.arena_status.value,
        arena_error=experiment.arena_error,
        arena_matches=[_match_to_payload(match) for match in experiment.arena_matches],
        created_at=experiment.created_at,
        updated_at=experiment.updated_at,
    )


def variants_to_records(experiment: Experiment) -> list[ExperimentVariantRecord]:
    """Create one row per variant, preserving the request order."""
    return [
        ExperimentVariantRecord(
            experiment_id=experiment.identifier,
            position=position,
            name=variant.name,
            target=target_to_payload(variant.target),
            run_id=variant.run_id,
        )
        for position, variant in enumerate(experiment.variants)
    ]


def experiment_from_stored(stored: StoredExperiment) -> Experiment:
    """Rehydrate an experiment with the live status of each variant run."""
    record = stored.record
    return Experiment(
        identifier=record.id,
        name=record.name,
        description=record.description,
        evaluation_id=record.evaluation_id,
        variants=tuple(
            ExperimentVariant(
                name=variant.record.name,
                target=target_from_payload(variant.record.target),
                run_id=variant.record.run_id,
                run_status=EvaluationRunStatus(variant.run_status),
            )
            for variant in stored.variants
        ),
        baseline_variant=record.baseline_variant,
        repetitions=record.repetitions,
        created_at=record.created_at,
        updated_at=record.updated_at,
        arena_criteria=record.arena_criteria,
        arena_status=ArenaStatus(record.arena_status),
        arena_error=record.arena_error,
        arena_matches=tuple(_match_from_payload(match) for match in record.arena_matches),
    )


def _match_to_payload(match: ArenaMatch) -> dict[str, object]:
    return {
        "case_id": str(match.case_id),
        "contestants": list(match.contestants),
        "winner": match.winner,
    }


def _match_from_payload(payload: Mapping[str, object]) -> ArenaMatch:
    contestants = payload["contestants"]
    if not isinstance(contestants, list):
        raise TypeError("arena match contestants must be a list")
    return ArenaMatch(
        case_id=UUID(str(payload["case_id"])),
        contestants=tuple(str(name) for name in contestants),
        winner=str(payload["winner"]),
    )
