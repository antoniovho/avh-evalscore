from evalscore.domain.model.evaluations.evaluation import DeepEvalMetricKind
from evalscore.domain.model.evaluations.metric_catalog import METRIC_CATALOG


class TestMetricCatalog:
    def test_when_catalog_is_read_expect_exactly_one_definition_per_supported_metric(
        self,
    ) -> None:
        kinds = [definition.kind for definition in METRIC_CATALOG]

        assert sorted(kinds) == sorted(DeepEvalMetricKind)

    def test_when_metric_requires_criteria_expect_only_g_eval(self) -> None:
        requiring = {
            definition.kind for definition in METRIC_CATALOG if definition.requires_criteria
        }

        assert requiring == {DeepEvalMetricKind.G_EVAL}
