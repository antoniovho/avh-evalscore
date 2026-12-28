"""Explicit serialization of optimization jobs and their run snapshots."""

from datetime import datetime
from uuid import UUID

from evalscore.domain.model.optimizations.prompt_optimization import (
    OptimizationSettings,
    OptimizationStatus,
    PromptOptimization,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.dtos.evaluation_run_dto import (  # noqa: E501
    EvaluationRunRecord,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.mappers.evaluation_run_persistence_mapper import (  # noqa: E501
    run_from_record,
    run_to_record,
)
from evalscore.infrastructure.adapters.output.optimizations.persistence.dtos.prompt_optimization_dto import (  # noqa: E501
    PromptOptimizationRecord,
)


def job_to_record(job: PromptOptimization) -> PromptOptimizationRecord:
    run = run_to_record(job.source_run)
    return PromptOptimizationRecord(
        id=job.identifier,
        evaluation_id=job.source_run.evaluation_id,
        source_run_id=run.id,
        source={
            "snapshot": run.snapshot,
            "created_at": run.created_at.isoformat(),
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "finished_at": run.finished_at.isoformat() if run.finished_at else None,
        },
        configuration={
            "metric_ids": list(job.metric_ids),
            "training_case_ids": [str(i) for i in job.training_case_ids],
            "iterations": job.settings.iterations,
            "max_candidates": job.settings.max_candidates,
            "random_seed": job.settings.random_seed,
        },
        candidates=[
            {"version": version, "changed": changed}
            for version, changed in zip(job.candidate_versions, job.changed_from_base, strict=True)
        ],
        status=job.status.value,
        error=job.error,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


def job_from_record(record: PromptOptimizationRecord) -> PromptOptimization:
    source, config = record.source, record.configuration
    run = run_from_record(
        EvaluationRunRecord(
            id=record.source_run_id,
            evaluation_id=record.evaluation_id,
            snapshot=source["snapshot"],
            status="COMPLETED",
            created_at=datetime.fromisoformat(source["created_at"]),
            started_at=datetime.fromisoformat(source["started_at"])
            if source["started_at"]
            else None,
            finished_at=datetime.fromisoformat(source["finished_at"])
            if source["finished_at"]
            else None,
            error=None,
        )
    )
    return PromptOptimization(
        record.id,
        run,
        tuple(config["metric_ids"]),
        tuple(UUID(i) for i in config["training_case_ids"]),
        OptimizationSettings(config["iterations"], config["max_candidates"], config["random_seed"]),
        OptimizationStatus(record.status),
        record.created_at,
        record.updated_at,
        tuple(c["version"] for c in record.candidates),
        tuple(c["changed"] for c in record.candidates),
        record.error,
    )
