import httpx
import pytest
from avh_evalscore_server.models.create_evaluation_case_request import CreateEvaluationCaseRequest
from avh_evalscore_server.models.create_evaluation_request import CreateEvaluationRequest
from avh_evalscore_server.models.evaluation import Evaluation
from avh_evalscore_server.models.update_evaluation_request import UpdateEvaluationRequest
from fastapi import APIRouter, Body, FastAPI, Path
from fastapi.encoders import jsonable_encoder

from evalscore.infrastructure.adapters.input.rest.evaluations.evaluation_mapper import (
    EvaluationRestMapper,
)
from tests.mothers.evaluations import an_evaluation


class TestGeneratedContract:
    async def test_when_patch_omits_fields_expect_only_explicit_fields_marked_as_set(self) -> None:
        router = APIRouter()

        @router.patch("/evaluations")
        async def patch(request: UpdateEvaluationRequest = Body(...)) -> dict:  # noqa: B008
            return {"fields": sorted(request.model_fields_set)}

        application = FastAPI()
        application.include_router(router)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=application), base_url="http://test"
        ) as client:
            response = await client.patch("/evaluations", json={"description": None})

        assert response.status_code == 200
        assert response.json() == {"fields": ["description"]}

    async def test_when_nested_oneof_body_is_received_expect_parsed_target_and_wire_response(
        self,
    ) -> None:
        router = APIRouter()

        @router.post("/evaluations", response_model=Evaluation, status_code=201)
        async def create(request: CreateEvaluationRequest = Body(...)) -> Evaluation:  # noqa: B008
            assert request.target.actual_instance.profile == "runtime"
            return EvaluationRestMapper.to_evaluation(an_evaluation())

        application = FastAPI()
        application.include_router(router)
        payload = jsonable_encoder(EvaluationRestMapper.to_evaluation(an_evaluation()).to_dict())
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=application), base_url="http://test"
        ) as client:
            response = await client.post("/evaluations", json=payload)

        assert response.status_code == 201
        assert response.json()["id"] == payload["id"]
        assert response.json()["target"] == payload["target"]
        assert response.json().keys() == payload.keys()
        assert "actual_instance" not in response.text

    @pytest.mark.parametrize(
        "payload",
        [
            {"kind": "UNKNOWN", "input": "prompt"},
            {"kind": "SINGLE_TURN"},
            {"kind": "MULTI_TURN", "messages": []},
        ],
        ids=["unknown-kind", "missing-input", "empty-conversation"],
    )
    async def test_when_union_body_is_invalid_expect_rejection_before_endpoint(
        self, payload: dict
    ) -> None:
        router = APIRouter()

        @router.post("/evaluations/{identifier}/cases")
        async def create(
            identifier: str = Path(...),
            request: CreateEvaluationCaseRequest = Body(...),  # noqa: B008
        ) -> dict:
            pytest.fail("invalid union payload reached the endpoint")

        application = FastAPI()
        application.include_router(router)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=application), base_url="http://test"
        ) as client:
            response = await client.post("/evaluations/example/cases", json=payload)

        assert response.status_code == 422

    def test_when_router_is_mounted_expect_response_schema_and_source_route_preserved(self) -> None:
        router = APIRouter()

        @router.get("/evaluations", response_model=Evaluation, tags=["Evaluations"])
        async def get() -> Evaluation:
            return EvaluationRestMapper.to_evaluation(an_evaluation())

        application = FastAPI()
        application.include_router(router)

        schema = application.openapi()

        operation = schema["paths"]["/evaluations"]["get"]
        assert operation["tags"] == ["Evaluations"]
        assert operation["responses"]["200"]["content"]["application/json"]["schema"] == {
            "$ref": "#/components/schemas/Evaluation"
        }
        assert "target" in schema["components"]["schemas"]["Evaluation"]["properties"]
        assert router.routes[0].endpoint is get
