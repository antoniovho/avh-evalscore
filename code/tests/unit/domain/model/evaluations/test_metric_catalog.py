from evalscore.domain.model.evaluations.metric_catalog import (
    METRIC_CATALOG,
    MetricKind,
    metric_definition,
)
from tests.mothers.evaluations import a_trajectory_case


class TestMetricCatalog:
    def test_when_catalog_is_read_expect_exactly_one_definition_per_supported_metric(
        self,
    ) -> None:
        kinds = [definition.kind for definition in METRIC_CATALOG]

        assert sorted(kinds) == sorted(MetricKind)

    def test_when_metric_needs_no_judge_expect_only_deterministic_metrics(self) -> None:
        without_judge = {
            definition.kind for definition in METRIC_CATALOG if not definition.requires_judge
        }

        assert without_judge == {
            MetricKind.EXACT_MATCH,
            MetricKind.PATTERN_MATCH,
            MetricKind.TOOL_CORRECTNESS,
            MetricKind.TOOL_PERMISSION,
            MetricKind.AGENT_LOOP_DETECTION,
        }


class TestUnmetCaseRequirements:
    def test_when_case_has_required_fields_expect_none(self) -> None:
        definition = metric_definition(MetricKind.EXACT_MATCH)

        assert definition.unmet_case_requirements(a_trajectory_case()) is None

    def test_when_case_kind_is_unsupported_expect_supported_kinds_listed(self) -> None:
        definition = metric_definition(MetricKind.ROLE_ADHERENCE)

        reason = definition.unmet_case_requirements(a_trajectory_case())

        assert reason == (
            "ROLE_ADHERENCE does not support TRAJECTORY cases; supported case kinds: MULTI_TURN"
        )

    def test_when_case_lacks_required_field_expect_missing_field_listed(self) -> None:
        definition = metric_definition(MetricKind.FAITHFULNESS)

        reason = definition.unmet_case_requirements(a_trajectory_case())

        assert reason == "FAITHFULNESS requires case fields: retrievalContext"
