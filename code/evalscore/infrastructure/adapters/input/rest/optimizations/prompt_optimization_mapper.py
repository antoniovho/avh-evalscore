"""REST boundary for optimization commands and public job state."""

from avh_evalscore_server.models.pagination import Pagination
from avh_evalscore_server.models.prompt_optimization import (
    PromptOptimization as ApiPromptOptimization,
)
from avh_evalscore_server.models.prompt_optimization_candidate import PromptOptimizationCandidate
from avh_evalscore_server.models.prompt_optimization_list_response import (
    PromptOptimizationListResponse,
)
from avh_evalscore_server.models.prompt_ref import PromptRef

from evalscore.application.commands.optimizations import (
    CreateOptimizationExperimentCommand,
    CreatePromptOptimizationCommand,
)
from evalscore.application.queries.optimizations import (
    ListPromptOptimizationsQuery,
    PromptOptimizationPage,
)
from evalscore.domain.model.optimizations.prompt_optimization import (
    OptimizationSettings,
    PromptOptimization,
)
from evalscore.infrastructure.adapters.input.rest.common.api_value import sort_order


class PromptOptimizationRestMapper:
    @staticmethod
    def to_create_command(request) -> CreatePromptOptimizationCommand:
        return CreatePromptOptimizationCommand(
            request.source_run_id,
            tuple(request.metric_ids) if request.metric_ids is not None else None,
            OptimizationSettings(request.iterations, request.max_candidates, request.random_seed),
        )

    @staticmethod
    def to_experiment_command(identifier, request) -> CreateOptimizationExperimentCommand:
        return CreateOptimizationExperimentCommand(identifier, request.name, request.repetitions)

    @staticmethod
    def to_query(offset, limit, order, evaluation_id) -> ListPromptOptimizationsQuery:
        return ListPromptOptimizationsQuery(
            0 if offset is None else offset,
            20 if limit is None else limit,
            sort_order(order),
            evaluation_id,
        )

    @staticmethod
    def to_job(job: PromptOptimization) -> ApiPromptOptimization:
        base = job.source_run.prompt_snapshot
        return ApiPromptOptimization(
            id=job.identifier,
            evaluationId=job.source_run.evaluation_id,
            sourceRunId=job.source_run.identifier,
            status=job.status.value,
            algorithm="GEPA",
            metricIds=list(job.metric_ids),
            trainingCaseIds=list(job.training_case_ids),
            basePromptRef=PromptRef(
                source=base.source.value, promptId=base.prompt_id, version=base.version
            ),
            iterations=job.settings.iterations,
            maxCandidates=job.settings.max_candidates,
            randomSeed=job.settings.random_seed,
            createdAt=job.created_at,
            updatedAt=job.updated_at,
            error=job.error,
            candidates=[
                PromptOptimizationCandidate(
                    promptRef=PromptRef(
                        source="LOCAL", promptId=str(job.identifier), version=version
                    ),
                    changedFromBase=changed,
                )
                for version, changed in zip(
                    job.candidate_versions, job.changed_from_base, strict=True
                )
            ],
        )

    @staticmethod
    def to_page(page: PromptOptimizationPage) -> PromptOptimizationListResponse:
        return PromptOptimizationListResponse(
            data=[PromptOptimizationRestMapper.to_job(j) for j in page.data],
            pagination=Pagination(offset=page.offset, limit=page.limit, total=page.total),
        )
